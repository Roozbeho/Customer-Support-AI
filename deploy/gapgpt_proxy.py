"""Opt-in CONNECT tunnel restricted to the GapGPT TLS endpoint."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable

HOST = "api.gapgpt.ir"
PORT = 443
TARGET = f"{HOST}:{PORT}".encode("ascii")
MAX_HEADER = 4096
MAX_CONNECTIONS = 4


class Proxy:
    def __init__(
        self,
        connect: Callable[
            [str, int], Awaitable[tuple[asyncio.StreamReader, asyncio.StreamWriter]]
        ] = asyncio.open_connection,
    ) -> None:
        self.connect = connect
        self.active = 0

    async def handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        if self.active >= MAX_CONNECTIONS:
            writer.write(b"HTTP/1.1 503 Service Unavailable\r\nConnection: close\r\n\r\n")
            writer.close()
            return
        self.active += 1
        upstream = None
        try:
            try:
                async with asyncio.timeout(5):
                    headers = await reader.readuntil(b"\r\n\r\n")
                    request, *_ = headers.split(b"\r\n")
                    if len(headers) > MAX_HEADER or request != b"CONNECT " + TARGET + b" HTTP/1.1":
                        writer.write(b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n")
                        await writer.drain()
                        return
                    upstream_reader, upstream = await self.connect(HOST, PORT)
            except (TimeoutError, OSError, asyncio.LimitOverrunError, asyncio.IncompleteReadError):
                writer.write(b"HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\n\r\n")
                await writer.drain()
                return
            writer.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            await writer.drain()
            async with asyncio.timeout(60):
                await self._tunnel(reader, writer, upstream_reader, upstream)
        except (TimeoutError, OSError):
            pass
        finally:
            for connection in (writer, upstream):
                if connection is not None:
                    connection.close()
            self.active -= 1

    @staticmethod
    async def _tunnel(
        peer_reader: asyncio.StreamReader,
        peer_writer: asyncio.StreamWriter,
        upstream_reader: asyncio.StreamReader,
        upstream_writer: asyncio.StreamWriter,
    ) -> None:
        async def copy(source: asyncio.StreamReader, target: asyncio.StreamWriter) -> None:
            while block := await source.read(16_384):
                target.write(block)
                await target.drain()

        tasks = (
            asyncio.create_task(copy(peer_reader, upstream_writer)),
            asyncio.create_task(copy(upstream_reader, peer_writer)),
        )
        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)


async def main() -> None:
    proxy = Proxy()
    server = await asyncio.start_server(proxy.handle, "0.0.0.0", 8080, limit=MAX_HEADER)
    async with server:
        with contextlib.suppress(asyncio.CancelledError):
            await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
