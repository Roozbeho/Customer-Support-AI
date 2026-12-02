"""Protected byte-range access to immutable recordings."""

import hashlib
import re
import secrets
from collections.abc import AsyncIterator
from time import time
from typing import Annotated, BinaryIO
from uuid import UUID

import anyio
from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ValidationError
from redis.exceptions import RedisError
from sqlalchemy import insert, select
from sqlalchemy.exc import SQLAlchemyError
from starlette.types import Receive, Scope, Send

from support_ai.auth import (
    BearerCredentials,
    CurrentPrincipal,
    Principal,
    TokenIdentity,
    active_principal,
    forbidden,
    load_principal,
    unauthorized,
)
from support_ai.errors import ApiError, ErrorResponse
from support_ai.persistence.schema_v1 import audio_files, audit_logs, calls, upload_attempts
from support_ai.persistence.storage import ObjectReference, ObjectStorage, StorageError

router = APIRouter(prefix="/api/v1/calls", tags=["recordings"])
_RANGE = re.compile(r"bytes=([0-9]{0,12})-([0-9]{0,12})")
_COOKIE = "support_recording"
_COOKIE_VALUE = re.compile(r"[A-Za-z0-9_-]{43}")
_ROTATE = """
redis.call('SET', KEYS[1], ARGV[1], 'EX', ARGV[2])
if #KEYS == 2 and redis.call('GET', KEYS[2]) == ARGV[1] then
    redis.call('DEL', KEYS[2])
end
"""
_REVOKE = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
    redis.call('DEL', KEYS[1])
end
"""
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


class MediaGrant(BaseModel):
    actor: UUID
    issuer: str
    subject: str
    client_id: str
    session_id: str | None = None

    @classmethod
    def for_principal(cls, principal: Principal) -> "MediaGrant":
        identity = principal.identity
        return cls(
            actor=principal.id,
            issuer=identity.issuer,
            subject=identity.subject,
            client_id=identity.client_id,
            session_id=identity.session_id,
        )


class MediaSession(BaseModel):
    expires_in: int


def _unavailable() -> ApiError:
    return ApiError(503, "media_session_unavailable", "Recording session is unavailable.")


def _grant_key(request: Request, call_id: UUID, token: str) -> str:
    digest = hashlib.sha256(token.encode("ascii")).hexdigest()
    return f"{request.app.state.settings.redis_namespace}:media:{call_id}:{digest}"


def _cookie_name(player: UUID | None) -> str:
    return f"{_COOKIE}_{player.hex}" if player else _COOKIE


def _presented(request: Request, call_id: UUID, player: UUID | None) -> str | None:
    token = request.cookies.get(_cookie_name(player))
    if token and _COOKIE_VALUE.fullmatch(token):
        return _grant_key(request, call_id, token)
    return None


def _cookie_path(call_id: UUID) -> str:
    return f"/api/v1/calls/{call_id}/audio"


def _session_origin(request: Request) -> str:
    origin: str | None = request.app.state.settings.frontend_origin
    if origin is None or request.headers.getlist("origin") != [origin]:
        raise forbidden()
    return origin


async def _check_recording(request: Request, call_id: UUID, principal: Principal) -> Principal:
    if not principal.full_recordings:
        raise ApiError(404, "not_found", "Recording not found.")
    async with request.app.state.database() as session:
        current = await load_principal(session, principal.identity)
        if not current.full_recordings or not await session.scalar(
            select(calls.c.id)
            .join(audio_files, audio_files.c.call_id == calls.c.id)
            .where(calls.c.id == call_id, calls.c.registered_at.is_not(None))
        ):
            raise ApiError(404, "not_found", "Recording not found.")
    return current


@router.post("/{call_id}/audio/session")
async def mint_media_session(
    request: Request,
    response: Response,
    principal: CurrentPrincipal,
    call_id: UUID,
    player: UUID | None = None,
) -> MediaSession:
    origin = _session_origin(request)
    current = await _check_recording(request, call_id, principal)
    expires_at = principal.identity.expires_at
    ttl = min(120, int(expires_at - time())) if expires_at is not None else 0
    if ttl <= 0:
        raise unauthorized()
    token = secrets.token_urlsafe(32)
    keys = [_grant_key(request, call_id, token)]
    if prior := _presented(request, call_id, player):
        keys.append(prior)
    try:
        await request.app.state.cache.eval(
            _ROTATE,
            len(keys),
            *keys,
            MediaGrant.for_principal(current).model_dump_json(),
            ttl,
        )
    except RedisError:
        raise _unavailable() from None
    response.set_cookie(
        _cookie_name(player),
        token,
        max_age=ttl,
        path=_cookie_path(call_id),
        httponly=True,
        secure=origin.startswith("https://"),
        samesite="strict",
    )
    return MediaSession(expires_in=ttl)


@router.delete("/{call_id}/audio/session", status_code=204)
async def revoke_media_session(
    request: Request, principal: CurrentPrincipal, call_id: UUID, player: UUID | None = None
) -> Response:
    origin = _session_origin(request)
    current = await _check_recording(request, call_id, principal)
    if prior := _presented(request, call_id, player):
        try:
            await request.app.state.cache.eval(
                _REVOKE,
                1,
                prior,
                MediaGrant.for_principal(current).model_dump_json(),
            )
        except RedisError:
            raise _unavailable() from None
    response = Response(status_code=204)
    response.delete_cookie(
        _cookie_name(player),
        path=_cookie_path(call_id),
        httponly=True,
        secure=origin.startswith("https://"),
        samesite="strict",
    )
    return response


async def recording_principal(
    request: Request, call_id: UUID, credentials: BearerCredentials, player: UUID | None = None
) -> Principal:
    if "authorization" in request.headers:
        return await active_principal(request, credentials)
    origin = request.app.state.settings.frontend_origin
    if (
        origin is None
        or request.headers.get("sec-fetch-site") != "same-origin"
        or request.headers.get("sec-fetch-dest") != "audio"
        or request.headers.getlist("origin") not in ([], [origin])
    ):
        raise unauthorized()
    key = _presented(request, call_id, player)
    if key is None:
        raise unauthorized()
    try:
        stored = await request.app.state.cache.get(key)
    except RedisError:
        raise _unavailable() from None
    if stored is None:
        raise unauthorized()
    try:
        grant = MediaGrant.model_validate_json(stored)
        async with request.app.state.database() as session:
            current = await load_principal(
                session, TokenIdentity(grant.issuer, grant.subject, grant.client_id)
            )
    except ValidationError:
        raise unauthorized() from None
    except SQLAlchemyError:
        raise _unavailable() from None
    if current.id != grant.actor:
        raise forbidden()
    return current


_AUDIO_TYPES = {
    mime: {"schema": {"type": "string", "format": "binary"}} for mime in _MEDIA_EXTENSIONS
}


_CONTENT_RANGE = {"schema": {"type": "string"}, "description": "HTTP byte range"}
_ACCEPT_RANGES = {"schema": {"type": "string", "enum": ["bytes"]}}


@router.get(
    "/{call_id}/audio",
    response_class=Response,
    description="Use a bearer token or a valid same-origin recording session cookie.",
    openapi_extra={
        "parameters": [
            {
                "name": "Range",
                "in": "header",
                "schema": {"type": "string"},
            }
        ]
    },
    responses={
        404: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
        200: {
            "description": "Original recording",
            "content": _AUDIO_TYPES,
            "headers": {"Accept-Ranges": _ACCEPT_RANGES},
        },
        206: {
            "description": "Original recording byte range",
            "content": _AUDIO_TYPES,
            "headers": {"Accept-Ranges": _ACCEPT_RANGES, "Content-Range": _CONTENT_RANGE},
        },
        416: {
            "description": "Range unavailable",
            "model": ErrorResponse,
            "headers": {"Content-Range": _CONTENT_RANGE},
        },
    },
)
async def audio(
    request: Request, principal: Annotated[Principal, Depends(recording_principal)], call_id: UUID
) -> Response:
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
