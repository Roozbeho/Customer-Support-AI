"""Fresh fake model interpreter used by the actual Unix and ownership tests."""

import asyncio
import hashlib
import os
import socket
import sys
from pathlib import Path

from support_ai.local_ml.child import Work
from support_ai.local_ml.isolation import bind_to_parent
from support_ai.local_ml.wire import (
    REPLY_BYTES,
    REQUEST_BYTES,
    Classify,
    Success,
    frame,
    read_frame,
)


async def serve(connection: socket.socket, mode: str) -> None:
    reader, writer = await asyncio.open_unix_connection(sock=connection)
    writer.write(frame(Success(data={"armed": True}), REPLY_BYTES))
    await writer.drain()
    try:
        while True:
            work = Work.model_validate_json(await read_frame(reader, REQUEST_BYTES + 4096))
            body = work.request.body
            if isinstance(body, Classify):
                signal = body.segments[0].text
                if signal == "wait":
                    await asyncio.sleep(60)
                if signal == "die":
                    os._exit(17)
            digest = (
                hashlib.sha256(Path(work.spool).read_bytes()).hexdigest() if work.spool else None
            )
            reply = Success(data={"mode": mode, "pid": os.getpid(), "digest": digest})
            writer.write(frame(reply, REPLY_BYTES))
            await writer.drain()
    finally:
        writer.close()
        await writer.wait_closed()


if __name__ == "__main__":
    parent, channel, lock, mode = sys.argv[1:]
    bind_to_parent(int(parent))
    if lock != "-":
        os.set_inheritable(int(lock), False)
    with socket.socket(fileno=int(channel)) as sock:
        asyncio.run(serve(sock, mode))
