"""Bounded worker-to-runner protocol. Only the host runner supplies local paths."""

from __future__ import annotations

import asyncio
import socket
import struct
import time
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, BinaryIO, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, TypeAdapter

from support_ai.providers import ProviderError

MAX_AUDIO_BYTES = 32 * 1024 * 1024
MAX_CALL_SECONDS = 1800
REQUEST_BYTES = 512 * 1024
REPLY_BYTES = 1024 * 1024
BLOCK_BYTES = 64 * 1024
HEADER = struct.Struct("!I")

Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Code = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")]


class WireModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Health(WireModel):
    operation: Literal["health"] = "health"


class Audio(WireModel):
    operation: Literal["audio"] = "audio"
    size: Annotated[int, Field(ge=1, le=MAX_AUDIO_BYTES)]
    sha256: Digest
    duration_ms: Annotated[int, Field(ge=1, le=900_000)]


class SourceSegment(WireModel):
    id: Annotated[str, Field(min_length=1, max_length=80)]
    text: Annotated[str, Field(min_length=1, max_length=10_000)]
    offset: Annotated[int, Field(ge=0, le=10_000)] = 0


class Department(WireModel):
    code: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$")]
    description: Annotated[str, Field(min_length=1, max_length=12_128)]


class Classify(WireModel):
    operation: Literal["classify"] = "classify"
    segments: Annotated[tuple[SourceSegment, ...], Field(min_length=1, max_length=600)]
    departments: Annotated[tuple[Department, ...], Field(min_length=1, max_length=100)]


Operation = Annotated[Health | Audio | Classify, Field(discriminator="operation")]


class Request(WireModel):
    deadline: Annotated[float, Field(gt=0)]
    body: Operation


class Success(WireModel):
    status: Literal["success"] = "success"
    data: dict[str, JsonValue]


class Failure(WireModel):
    status: Literal["failure"] = "failure"
    code: Code
    retryable: bool = False


Reply = Annotated[Success | Failure, Field(discriminator="status")]
REPLY = TypeAdapter[Reply](Reply)


def frame(message: BaseModel, limit: int) -> bytes:
    body = message.model_dump_json().encode()
    if not 0 < len(body) <= limit:
        raise ValueError("invalid frame length")
    return HEADER.pack(len(body)) + body


def frame_length(header: bytes, limit: int) -> int:
    (length,) = HEADER.unpack(header)
    if not 0 < length <= limit:
        raise ValueError("invalid frame length")
    return int(length)


async def read_frame(reader: asyncio.StreamReader, limit: int) -> bytes:
    return await reader.readexactly(frame_length(await reader.readexactly(HEADER.size), limit))


def _remaining(deadline: float, cancelled: Callable[[], bool]) -> float:
    if cancelled():
        raise ProviderError("ml_cancelled", retryable=True)
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise TimeoutError
    return seconds


def _read_exact(
    connection: socket.socket, count: int, deadline: float, cancelled: Callable[[], bool]
) -> bytes:
    payload = bytearray()
    while len(payload) < count:
        connection.settimeout(min(0.25, _remaining(deadline, cancelled)))
        try:
            chunk = connection.recv(count - len(payload))
        except TimeoutError:
            continue
        if not chunk:
            raise ConnectionError("runner disconnected")
        payload.extend(chunk)
    return bytes(payload)


def _send(
    connection: socket.socket, payload: bytes, deadline: float, cancelled: Callable[[], bool]
) -> None:
    pending = memoryview(payload)
    while pending:
        connection.settimeout(min(0.25, _remaining(deadline, cancelled)))
        try:
            sent = connection.send(pending)
        except TimeoutError:
            continue
        if sent == 0:
            raise ConnectionError("runner disconnected")
        pending = pending[sent:]


def call(
    path: Path,
    request: Request,
    *,
    audio: BinaryIO | None = None,
    cancelled: Callable[[], bool] = lambda: False,
) -> dict[str, JsonValue]:
    deadline = request.deadline
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.settimeout(_remaining(deadline, cancelled))
            connection.connect(str(path))
            _send(connection, frame(request, REQUEST_BYTES), deadline, cancelled)
            if isinstance(request.body, Audio):
                if audio is None:
                    raise ValueError("audio stream is required")
                remaining = request.body.size
                while remaining:
                    _remaining(deadline, cancelled)
                    block = audio.read(min(remaining, BLOCK_BYTES))
                    if not block or len(block) > remaining:
                        raise ValueError("audio size does not match")
                    _send(connection, block, deadline, cancelled)
                    remaining -= len(block)
                if audio.read(1):
                    raise ValueError("audio size does not match")
            header = _read_exact(connection, HEADER.size, deadline, cancelled)
            payload = _read_exact(
                connection, frame_length(header, REPLY_BYTES), deadline, cancelled
            )
            reply = REPLY.validate_json(payload)
    except TimeoutError:
        raise ProviderError("ml_timeout", retryable=True) from None
    except OSError:
        raise ProviderError("ml_unavailable", retryable=True) from None
    except ValueError:
        raise ProviderError("ml_protocol_error", retryable=False) from None
    if isinstance(reply, Failure):
        raise ProviderError(reply.code, retryable=reply.retryable)
    return reply.data
