"""Project Unix-socket supervisor with one warm child per compute lane."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import fcntl
import hashlib
import json
import os
import signal
import socket
import stat
import sys
import tempfile
import time
from collections.abc import Coroutine, Iterator
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from support_ai.local_ml.asr_contract import AsrOutput
from support_ai.local_ml.assets import Assets, verify_assets
from support_ai.local_ml.child import Mode, Work
from support_ai.local_ml.isolation import child_env, deny_network
from support_ai.local_ml.ownership import GpuLock, GpuStillOwned, gpu_uuid
from support_ai.local_ml.wire import (
    BLOCK_BYTES,
    MAX_CALL_SECONDS,
    REPLY,
    REPLY_BYTES,
    REQUEST_BYTES,
    Audio,
    Failure,
    Health,
    Reply,
    Request,
    Success,
    frame,
    read_frame,
)

MAX_CLIENTS = 8
ASR_QUANTIZED: tuple[Mode, ...] = ("taraneh_int8", "taraneh_nf4")
ASR_RETRY = frozenset({"asr_cuda_load_oom", "asr_cuda_decode_oom", "asr_quantization_unavailable"})
ASR_GPU_UNAVAILABLE = "asr_cuda_unavailable"
ASR_FALLBACK_RECHECK_SECONDS = 300


@dataclass
class Child:
    mode: Mode
    process: asyncio.subprocess.Process
    reader: asyncio.StreamReader
    writer: asyncio.StreamWriter


class Lane:
    def __init__(self, assets: Assets, gpu: GpuLock | None) -> None:
        self.assets = assets
        self.gpu = gpu
        self.lock = asyncio.Lock()
        self.child: Child | None = None
        self.cleanup: asyncio.Task[None] | None = None

    def command(self, channel_fd: int, lock_fd: int | None, mode: Mode) -> list[str]:
        path = self.assets.mizan if mode in {"mizan", "mizan_short"} else self.assets.taraneh
        return [
            sys.executable,
            "-I",
            "-m",
            "support_ai.local_ml.child",
            str(os.getpid()),
            str(channel_fd),
            str(lock_fd) if lock_fd is not None else "-",
            mode,
            str(path),
        ]

    async def start_child(self, mode: Mode) -> None:
        parent_channel, child_channel = socket.socketpair()
        with parent_channel, child_channel:
            parent_channel.setblocking(False)
            fd = child_channel.fileno()
            lock_fd = self.gpu.fd if self.gpu is not None else None
            if self.gpu is not None and lock_fd is None:
                raise RuntimeError("GPU ownership is unavailable")
            pass_fds = (fd,) if lock_fd is None else (fd, lock_fd)
            launch = asyncio.create_task(
                asyncio.create_subprocess_exec(
                    *self.command(fd, lock_fd, mode),
                    pass_fds=pass_fds,
                    start_new_session=True,
                    env=child_env(self.gpu.uuid if self.gpu is not None else None),
                    stdin=asyncio.subprocess.DEVNULL,
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL,
                )
            )
            process = None
            try:
                process = await asyncio.shield(launch)
                child_channel.close()
                reader, writer = await asyncio.open_unix_connection(sock=parent_channel.dup())
                self.child = Child(mode, process, reader, writer)
                ready = REPLY.validate_json(await read_frame(reader, REPLY_BYTES))
                if not isinstance(ready, Success) or ready.data != {"armed": True}:
                    raise RuntimeError("child did not confirm parent-death handling")
                if self.gpu is not None:
                    self.gpu.record(process.pid)
            except BaseException:
                if process is None:
                    process = await launch
                if process.returncode is None:
                    with contextlib.suppress(ProcessLookupError):
                        os.killpg(process.pid, signal.SIGKILL)
                await process.wait()
                await self.stop_child()
                raise

    async def _reap(self) -> None:
        if self.child is not None:
            child = self.child
            child.writer.close()
            if child.process.returncode is None:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(child.process.pid, signal.SIGKILL)
            async with asyncio.timeout(5):
                await child.process.wait()
                with contextlib.suppress(ConnectionError):
                    await child.writer.wait_closed()
            self.child = None
        if self.gpu is not None:
            for attempt in range(3):
                try:
                    await asyncio.to_thread(self.gpu.recover)
                except GpuStillOwned:
                    if attempt == 2:
                        raise
                    await asyncio.sleep(0.1 * (attempt + 1))
                else:
                    break

    async def stop_child(self) -> None:
        if self.cleanup is None or self.cleanup.done():
            if self.cleanup is not None and not self.cleanup.cancelled():
                self.cleanup.exception()
            self.cleanup = asyncio.create_task(self._reap())
        # Cancelled callers cannot abandon a child or the driver check.
        await asyncio.shield(self.cleanup)

    async def run(self, mode: Mode, work: Work) -> Reply:
        async with self.lock:
            try:
                if (
                    self.child is None
                    or self.child.mode != mode
                    or self.child.process.returncode is not None
                ):
                    await self.stop_child()
                    await self.start_child(mode)
                child = self.child
                if child is None:
                    raise RuntimeError("model child is unavailable")
                child.writer.write(frame(work, REQUEST_BYTES + 4096))
                await child.writer.drain()
                result = REPLY.validate_json(await read_frame(child.reader, REPLY_BYTES))
                if isinstance(result, Failure):
                    await self.stop_child()
                return result
            except (asyncio.IncompleteReadError, ConnectionError):
                await self.stop_child()
                return Failure(code="ml_worker_failed", retryable=True)
            except BaseException:
                await self.stop_child()
                raise


class Runner:
    def __init__(self, spool: Path, gpu_lane: Lane, cpu_lane: Lane) -> None:
        self.spool = spool
        self.gpu_lane = gpu_lane
        self.cpu_lane = cpu_lane
        self.clients: set[asyncio.Task[None]] = set()
        self.asr_lock = asyncio.Lock()
        self.mizan_lock = asyncio.Lock()
        self.asr_mode: Mode = "taraneh"
        self.asr_fallback: tuple[str, ...] = ()
        self.asr_recheck_at = 0.0
        self.mizan_mode: Mode = "mizan"

    async def _asr(self, work: Work) -> Reply:
        async with self.asr_lock:
            if self.asr_mode != "taraneh" and time.monotonic() >= self.asr_recheck_at:
                self.asr_mode, self.asr_fallback = "taraneh", ()
            if self.asr_mode == "taraneh_cpu":
                reply = await self.cpu_lane.run("taraneh_cpu", work)
            else:
                reply = await self.gpu_lane.run(self.asr_mode, work)
                if isinstance(reply, Failure) and reply.code in ASR_RETRY | {ASR_GPU_UNAVAILABLE}:
                    reply = await self._asr_recover(work, reply)
            if isinstance(reply, Success) and self.asr_fallback and not reply.data.get("fallback"):
                reply.data["fallback"] = list(self.asr_fallback)
            return reply

    async def _asr_recover(self, work: Work, failure: Failure) -> Reply:
        reasons = [*self.asr_fallback, f"{self.asr_mode}:{failure.code}"]
        remaining_modes = ASR_QUANTIZED
        if failure.code == ASR_GPU_UNAVAILABLE:
            remaining_modes = ()
        elif self.asr_mode in ASR_QUANTIZED:
            remaining_modes = ASR_QUANTIZED[ASR_QUANTIZED.index(self.asr_mode) + 1 :]
        elif self.asr_mode == "taraneh" and failure.code == "asr_cuda_decode_oom":
            remaining_modes = ("taraneh_cuda_small", *remaining_modes)
        for mode in remaining_modes:
            reply = await self.gpu_lane.run(mode, work)
            if isinstance(reply, Success):
                if self._asr_complete(reply):
                    self._prefer_asr(mode, reasons)
                    return reply
                reasons.append(f"{mode}:asr_incomplete")
                continue
            if reply.code not in ASR_RETRY:
                return reply
            reasons.append(f"{mode}:{reply.code}")
        reply = await self.cpu_lane.run("taraneh_cpu", work)
        if isinstance(reply, Success):
            reply.data["fallback"] = [*reasons]
            if self._asr_complete(reply):
                self._prefer_asr("taraneh_cpu", reasons)
        return reply

    @staticmethod
    def _asr_complete(reply: Success) -> bool:
        output = AsrOutput.model_validate_json(json.dumps(reply.data))
        return output.disposition in {"speech", "no_speech"}

    def _prefer_asr(self, mode: Mode, reasons: list[str]) -> None:
        self.asr_mode, self.asr_fallback = mode, tuple(reasons)
        self.asr_recheck_at = time.monotonic() + ASR_FALLBACK_RECHECK_SECONDS

    async def _infer(self, request: Request, spool: str | None = None) -> Reply:
        if isinstance(request.body, Health):
            return Success(data={"ready": True})
        work = Work(request=request, spool=spool)
        if isinstance(request.body, Audio):
            return await self._asr(work)
        async with self.mizan_lock:
            reply = await self.gpu_lane.run(self.mizan_mode, work)
            if (
                self.mizan_mode == "mizan"
                and isinstance(reply, Failure)
                and reply.code == "mizan_cuda_inference_oom"
            ):
                reply = await self.gpu_lane.run("mizan_short", work)
                if isinstance(reply, Success):
                    reply.data["fallback_reason"] = "mizan_cuda_inference_oom"
                if isinstance(reply, Success) and reply.data.get("incomplete") is False:
                    self.mizan_mode = "mizan_short"
            if isinstance(reply, Success) and self.mizan_mode == "mizan_short":
                reply.data["fallback_reason"] = "mizan_cuda_inference_oom"
            return reply

    async def _receive_audio(self, reader: asyncio.StreamReader, request: Request) -> Reply:
        audio = request.body
        if not isinstance(audio, Audio):
            raise ValueError("audio request required")
        with tempfile.NamedTemporaryFile(dir=self.spool, prefix="audio-") as stored:
            digest = hashlib.sha256()
            remaining = audio.size
            while remaining:
                block = await reader.readexactly(min(remaining, BLOCK_BYTES))
                digest.update(block)
                stored.write(block)
                remaining -= len(block)
            if digest.hexdigest() != audio.sha256:
                return Failure(code="ml_audio_digest_mismatch")
            stored.flush()
            return await self._with_disconnect(reader, self._infer(request, stored.name))

    async def handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        current = asyncio.current_task()
        if current is not None and len(self.clients) < MAX_CLIENTS:
            self.clients.add(current)
            try:
                await self._respond(reader, writer)
            finally:
                self.clients.discard(current)
        else:
            try:
                writer.write(frame(Failure(code="ml_busy", retryable=True), REPLY_BYTES))
                await writer.drain()
            except ConnectionError:
                pass
            finally:
                writer.close()

    async def _respond(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            try:
                async with asyncio.timeout(5):
                    request = Request.model_validate_json(await read_frame(reader, REQUEST_BYTES))
                remaining = request.deadline - time.monotonic()
                if remaining > MAX_CALL_SECONDS:
                    raise ValueError("deadline is beyond the supported limit")
                async with asyncio.timeout(remaining):
                    # Read the full bounded audio payload before watching for disconnect.
                    if isinstance(request.body, Audio):
                        reply = await self._receive_audio(reader, request)
                    else:
                        reply = await self._with_disconnect(reader, self._infer(request))
            except TimeoutError:
                reply = Failure(code="ml_timeout", retryable=True)
            except (ValidationError, ValueError):
                reply = Failure(code="ml_protocol_error")
            except (ConnectionError, asyncio.IncompleteReadError):
                return
            except (OSError, RuntimeError):
                reply = Failure(code="ml_worker_failed", retryable=True)
            writer.write(frame(reply, REPLY_BYTES))
            await writer.drain()
        except ConnectionError:
            pass
        finally:
            writer.close()
            with contextlib.suppress(ConnectionError):
                await writer.wait_closed()

    @staticmethod
    async def _with_disconnect(
        reader: asyncio.StreamReader, operation: Coroutine[object, object, Reply]
    ) -> Reply:
        run = asyncio.create_task(operation)
        disconnected = asyncio.create_task(reader.read(1))
        try:
            finished, _ = await asyncio.wait(
                {run, disconnected}, return_when=asyncio.FIRST_COMPLETED
            )
            if disconnected in finished:
                if disconnected.result():
                    raise ValueError("unexpected bytes after request body")
                raise ConnectionError("worker disconnected")
            return run.result()
        finally:
            disconnected.cancel()
            run.cancel()
            await asyncio.gather(disconnected, run, return_exceptions=True)

    async def shutdown(self) -> None:
        clients = tuple(self.clients)
        for client in clients:
            client.cancel()
        await asyncio.gather(*clients, return_exceptions=True)
        try:
            await self.gpu_lane.stop_child()
        finally:
            await self.cpu_lane.stop_child()


def private_directory(path: Path) -> None:
    path.mkdir(mode=0o700, exist_ok=True, parents=True)
    metadata = path.lstat()
    if (
        not stat.S_ISDIR(metadata.st_mode)
        or metadata.st_uid != os.getuid()
        or stat.S_IMODE(metadata.st_mode) != 0o700
    ):
        raise PermissionError("unsafe private runtime directory")


@contextlib.contextmanager
def project_lock(project: Path) -> Iterator[None]:
    private_directory(project)
    fd = os.open(project / "supervisor.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


async def serve(project: Path, gid: int, hub: Path, gpu_index: int) -> None:
    # Mount only this child directory into workers. The project and spool stay private.
    socket_dir = project / "socket"
    socket_dir.mkdir(mode=0o700, exist_ok=True)
    if (
        not socket_dir.is_dir()
        or socket_dir.is_symlink()
        or socket_dir.stat().st_uid != os.getuid()
    ):
        raise PermissionError("unsafe worker socket directory")
    os.chown(socket_dir, -1, gid)
    os.chmod(socket_dir, 0o710)
    path = socket_dir / "runner.sock"
    spool = project / "spool"
    private_directory(spool)
    gpu = GpuLock(Path("/run/lock"), gpu_uuid(gpu_index))
    gpu.acquire()
    try:
        for stale in spool.glob("audio-*"):
            stale.unlink()
        with tempfile.TemporaryDirectory(dir=project, prefix="models-") as model_view:
            assets = verify_assets(hub, Path(model_view))
            runner = Runner(spool, Lane(assets, gpu), Lane(assets, None))
            if path.exists() or path.is_symlink():
                if not stat.S_ISSOCK(path.lstat().st_mode):
                    raise PermissionError("unexpected file at runner socket")
                path.unlink()
            server = await asyncio.start_unix_server(runner.handle, path=path)
            try:
                os.chown(path, -1, gid)
                os.chmod(path, 0o660)
                stopped = asyncio.Event()
                loop = asyncio.get_running_loop()
                for sig in (signal.SIGINT, signal.SIGTERM):
                    loop.add_signal_handler(sig, stopped.set)
                await stopped.wait()
            finally:
                server.close()
                await server.wait_closed()
                await runner.shutdown()
                path.unlink(missing_ok=True)
    finally:
        gpu.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hub", required=True, type=Path)
    parser.add_argument("--project-dir", type=Path)
    parser.add_argument("--worker-gid", type=int, default=os.getgid())
    parser.add_argument("--gpu-index", type=int, default=0)
    parser.add_argument("--verify-assets", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    deny_network()
    if args.verify_assets:
        with tempfile.TemporaryDirectory(prefix="support-ai-verify-") as view:
            verify_assets(args.hub, Path(view))
        print("Verified pinned Taraneh and Mizan snapshots (offline)")
        return
    if args.project_dir is None or not args.project_dir.is_absolute():
        parser.error("--project-dir must be an absolute path")
    with project_lock(args.project_dir):
        asyncio.run(serve(args.project_dir, args.worker_gid, args.hub, args.gpu_index))


if __name__ == "__main__":
    main()
