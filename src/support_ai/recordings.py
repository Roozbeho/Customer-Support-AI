"""Protected byte-range access to immutable recordings."""

import re
from collections.abc import AsyncIterator
from typing import BinaryIO
from uuid import UUID

import anyio
from fastapi import APIRouter, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import insert, select
from starlette.types import Receive, Scope, Send

from support_ai.auth import CurrentPrincipal, load_principal
from support_ai.errors import ApiError
from support_ai.persistence.schema_v1 import audio_files, audit_logs, calls, upload_attempts
from support_ai.persistence.storage import ObjectReference, ObjectStorage, StorageError

router = APIRouter(prefix="/api/v1/calls", tags=["recordings"])
_RANGE = re.compile(r"bytes=([0-9]{0,12})-([0-9]{0,12})")
_MEDIA_EXTENSIONS = {
    "audio/wav": "wav",
    "audio/mpeg": "mp3",
    "audio/ogg": "ogg",
    "audio/flac": "flac",
    "audio/mp4": "m4a",
}


def _byte_range(value: str | None, total: int) -> tuple[int, int] | None:
    if value is None:
        return None
    match = _RANGE.fullmatch(value)
    if match:
        left, right = match.groups()
        if left:
            start = int(left)
            stop = min(int(right), total - 1) if right else total - 1
            if start <= stop:
                return start, stop
        elif right and int(right) > 0:
            return max(total - int(right), 0), total - 1
    raise ApiError(
        416,
        "invalid_range",
        "Requested byte range is unavailable.",
        headers={"Content-Range": f"bytes */{total}"},
    )


class RecordingResponse(StreamingResponse):
    def __init__(
        self,
        stream: BinaryIO,
        length: int,
        *,
        status_code: int,
        media_type: str,
        headers: dict[str, str],
    ) -> None:
        self.stream = stream
        # The URL and scope are resolved before the first byte is sent.
        super().__init__(
            self._chunks(length),
            status_code=status_code,
            media_type=media_type,
            headers=headers,
        )

    async def _chunks(self, remaining: int) -> AsyncIterator[bytes]:
        while remaining:
            chunk = await anyio.to_thread.run_sync(self.stream.read, min(remaining, 65536))
            if not chunk:
                raise StorageError("corrupt")
            remaining -= len(chunk)
            yield chunk

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            self.stream.close()


@router.get("/{call_id}/audio")
async def audio(request: Request, principal: CurrentPrincipal, call_id: UUID) -> Response:
    if not principal.full_recordings:
        raise ApiError(404, "not_found", "Recording not found.")
    async with request.app.state.database.begin() as session:
        current = await load_principal(session, principal.identity)
        if not current.full_recordings:
            raise ApiError(404, "not_found", "Recording not found.")
        rows = await session.execute(
            select(
                audio_files.c.mime_type,
                audio_files.c.byte_count,
                audio_files.c.availability,
                upload_attempts.c.bucket,
                upload_attempts.c.object_key,
            )
            .select_from(
                audio_files.join(
                    upload_attempts,
                    upload_attempts.c.id == audio_files.c.attempt_id,
                ).join(calls, calls.c.id == audio_files.c.call_id)
            )
            .where(
                audio_files.c.call_id == call_id,
                calls.c.registered_at.is_not(None),
            )
        )
        original = rows.one_or_none()
        if original is None:
            raise ApiError(404, "not_found", "Recording not found.")
        if original.availability != "AVAILABLE":
            raise ApiError(503, "audio_unavailable", "Recording is temporarily unavailable.")
        bounds = _byte_range(request.headers.get("range"), original.byte_count)
        await session.execute(
            insert(audit_logs).values(
                actor_id=current.id,
                action="audio.read",
                resource_type="call",
                resource_id=call_id,
                correlation_id=request.state.request_id,
                details={"partial": bounds is not None},
            )
        )

    storage: ObjectStorage | None = request.app.state.storage_reader
    if storage is None:
        raise ApiError(503, "storage_unavailable", "Recording storage is unavailable.")
    try:
        stream = await anyio.to_thread.run_sync(
            storage.open,
            ObjectReference(original.bucket, original.object_key),
            bounds,
        )
    except StorageError:
        raise ApiError(503, "storage_unavailable", "Recording storage is unavailable.") from None
    extension = _MEDIA_EXTENSIONS.get(original.mime_type, "bin")
    headers = {
        "Accept-Ranges": "bytes",
        "Cache-Control": "private, no-store",
        "Content-Disposition": f'inline; filename="recording.{extension}"',
        "X-Content-Type-Options": "nosniff",
    }
    content_length = original.byte_count
    if bounds is not None:
        start, stop = bounds
        content_length = stop - start + 1
        headers["Content-Range"] = f"bytes {start}-{stop}/{original.byte_count}"
    headers["Content-Length"] = str(content_length)
    return RecordingResponse(
        stream,
        content_length,
        status_code=200 if bounds is None else 206,
        media_type=original.mime_type if extension != "bin" else "application/octet-stream",
        headers=headers,
    )
