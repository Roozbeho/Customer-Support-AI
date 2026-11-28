"""Dedicated model interpreter. Parent-death handling precedes model imports."""

from __future__ import annotations

import asyncio
import os
import socket
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Literal, cast

from pydantic import JsonValue

from support_ai.local_ml.isolation import bind_to_parent, deny_network
from support_ai.local_ml.wire import (
    REPLY_BYTES,
    REQUEST_BYTES,
    Audio,
    Classify,
    Failure,
    Request,
    Success,
    WireModel,
    frame,
    read_frame,
)
from support_ai.providers import ProviderError

Mode = Literal[
    "taraneh",
    "mizan",
    "mizan_short",
    "taraneh_cuda_small",
    "taraneh_int8",
    "taraneh_nf4",
    "taraneh_cpu",
]
MODES = (
    "taraneh",
    "mizan",
    "mizan_short",
    "taraneh_cuda_small",
    "taraneh_int8",
    "taraneh_nf4",
    "taraneh_cpu",
)
Handler = Callable[[Request, Path | None], dict[str, JsonValue]]


class Work(WireModel):
    request: Request
    spool: str | None


def make_handler(mode: Mode, model_path: Path) -> Handler:
    if mode in {"mizan", "mizan_short"}:
        from support_ai.local_ml.mizan import load_handler as load_mizan

        return load_mizan(mode, model_path)
    from support_ai.local_ml.asr import load_handler as load_taraneh

    return load_taraneh(mode, model_path)


async def _serve(channel: socket.socket, mode: Mode, model_path: Path) -> None:
    reader, writer = await asyncio.open_unix_connection(sock=channel)
    handler = None
    try:
        writer.write(frame(Success(data={"armed": True}), REPLY_BYTES))
        await writer.drain()
        while True:
            work = Work.model_validate_json(await read_frame(reader, REQUEST_BYTES + 4096))
            try:
                if handler is None:
                    handler = make_handler(mode, model_path)
                body = work.request.body
                result: Success | Failure
                if isinstance(body, (Audio, Classify)):
                    result = Success(
                        data=handler(work.request, Path(work.spool) if work.spool else None)
                    )
                else:
                    result = Failure(code="ml_protocol_error")
            except ProviderError as exc:
                result = Failure(code=exc.code, retryable=exc.retryable)
            writer.write(frame(result, REPLY_BYTES))
            await writer.drain()
    except asyncio.IncompleteReadError:
        return
    finally:
        writer.close()
        await writer.wait_closed()


def main() -> None:
    parent, channel, lock, mode, model_path = sys.argv[1:]
    bind_to_parent(int(parent))
    deny_network()
    if lock != "-":
        os.set_inheritable(int(lock), False)
    if mode not in MODES:
        raise ValueError("invalid child mode")
    with socket.socket(fileno=int(channel)) as connection:
        os.set_inheritable(connection.fileno(), False)
        asyncio.run(_serve(connection, cast(Mode, mode), Path(model_path)))


if __name__ == "__main__":
    main()
