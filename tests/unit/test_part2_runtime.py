import asyncio
import hashlib
import io
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
import pytest_asyncio

from support_ai.local_ml import ownership
from support_ai.local_ml.assets import Assets, verify_file
from support_ai.local_ml.ownership import GpuLock, process_start
from support_ai.local_ml.supervisor import Lane, Runner
from support_ai.local_ml.wire import (
    REPLY,
    REPLY_BYTES,
    REQUEST_BYTES,
    Audio,
    Classify,
    Department,
    Failure,
    Health,
    Request,
    SourceSegment,
    call,
    frame,
    read_frame,
)
from support_ai.providers import ProviderError

FAKE_CHILD = Path(__file__).with_name("fixtures") / "local_ml_child.py"
UUID = "GPU-00000000-0000-0000-0000-000000000000"

pytestmark = pytest.mark.unit


class FakeLane(Lane):
    def command(self, channel_fd, lock_fd, mode):
        return [
            sys.executable,
            "-I",
            str(FAKE_CHILD),
            str(os.getpid()),
            str(channel_fd),
            str(lock_fd) if lock_fd is not None else "-",
            mode,
        ]


def audio_request(raw, *, digest=None):
    return Request(
        deadline=time.monotonic() + 5,
        body=Audio(
            size=len(raw), sha256=digest or hashlib.sha256(raw).hexdigest(), duration_ms=1000
        ),
    )


def classification(text="original", seconds=5):
    return Request(
        deadline=time.monotonic() + seconds,
        body=Classify(
            segments=(SourceSegment(id="s1", text=text),),
            departments=(Department(code="finance", description="billing"),),
        ),
    )


@pytest_asyncio.fixture
async def runtime(tmp_path, monkeypatch):
    monkeypatch.setattr(ownership, "gpu_processes", lambda _: set())
    socket_path = tmp_path / "test.sock"
    spool = tmp_path / "spool"
    spool.mkdir()
    assets = Assets(tmp_path, tmp_path)
    owner = GpuLock(tmp_path, UUID)
    owner.acquire()
    runner = Runner(spool, FakeLane(assets, owner), FakeLane(assets, None))
    server = await asyncio.start_unix_server(runner.handle, path=socket_path)
    try:
        yield socket_path, runner, owner
    finally:
        server.close()
        await server.wait_closed()
        await runner.shutdown()
        owner.close()


async def wait_for_child(runner):
    async with asyncio.timeout(3):
        while runner.gpu_lane.child is None:
            await asyncio.sleep(0.01)
    return runner.gpu_lane.child


@pytest.mark.asyncio
async def test_warm_reuse_verified_audio_and_exclusive_switch(runtime):
    path, runner, owner = runtime
    assert await asyncio.to_thread(
        call, path, Request(deadline=time.monotonic() + 5, body=Health())
    ) == {"ready": True}
    assert runner.gpu_lane.child is None
    raw = b"audio" * 20_000
    request = audio_request(raw)
    with pytest.raises(ProviderError, match="ml_audio_digest_mismatch"):
        await asyncio.to_thread(
            call, path, audio_request(raw, digest="0" * 64), audio=io.BytesIO(raw)
        )
    assert runner.gpu_lane.child is None
    audio = await asyncio.to_thread(call, path, request, audio=io.BytesIO(raw))
    warm = await asyncio.to_thread(call, path, request, audio=io.BytesIO(raw))
    assert audio == warm
    assert audio["digest"] == request.body.sha256
    assert audio["mode"] == "taraneh"
    assert not list(runner.spool.iterdir())
    with pytest.raises(BlockingIOError):
        GpuLock(owner.directory.parent, UUID).acquire()
    decision = await asyncio.to_thread(call, path, classification())
    assert decision["mode"] == "mizan"
    assert decision["pid"] != audio["pid"]
    assert process_start(audio["pid"]) is None


@pytest.mark.asyncio
async def test_disconnect_and_timeout_reap_owned_child(runtime):
    path, runner, _ = runtime
    await asyncio.to_thread(call, path, classification())
    child_pid = runner.gpu_lane.child.process.pid
    _, writer = await asyncio.open_unix_connection(path)
    writer.write(frame(classification("wait"), REQUEST_BYTES))
    await writer.drain()
    await asyncio.sleep(0.1)
    writer.close()
    await writer.wait_closed()
    async with asyncio.timeout(3):
        while process_start(child_pid) is not None:
            await asyncio.sleep(0.01)
    with pytest.raises(ProviderError, match="ml_timeout"):
        await asyncio.to_thread(call, path, classification("wait", seconds=1.5))
    decision = await asyncio.to_thread(call, path, classification())
    assert decision["pid"] != child_pid


@pytest.mark.asyncio
async def test_crashed_child_returns_retryable_and_next_request_recovers(runtime):
    path, runner, _ = runtime
    await asyncio.to_thread(call, path, classification())
    old_pid = runner.gpu_lane.child.process.pid
    with pytest.raises(ProviderError) as failure:
        await asyncio.to_thread(call, path, classification("die"))
    assert failure.value.retryable
    assert process_start(old_pid) is None
    assert (await asyncio.to_thread(call, path, classification()))["pid"] != old_pid


@pytest.mark.asyncio
async def test_wire_rejects_host_paths_and_over_limit_headers(runtime):
    path, runner, _ = runtime
    request = audio_request(b"a").model_dump(mode="json")
    request["body"]["path"] = "/etc/passwd"
    malformed = json.dumps(request).encode()
    for raw in (
        (REQUEST_BYTES + 1).to_bytes(4, "big"),
        len(malformed).to_bytes(4, "big") + malformed,
    ):
        reader, writer = await asyncio.open_unix_connection(path)
        writer.write(raw)
        await writer.drain()
        assert REPLY.validate_json(await read_frame(reader, REPLY_BYTES)) == Failure(
            code="ml_protocol_error"
        )
        writer.close()
        await writer.wait_closed()
    assert runner.gpu_lane.child is None


def test_seccomp_blocks_ip_but_keeps_local_transport():
    script = """
import errno
import socket
from support_ai.local_ml.isolation import deny_network
deny_network()
for family in (socket.AF_INET, socket.AF_INET6):
    try:
        socket.socket(family)
    except OSError as exc:
        assert exc.errno == errno.EPERM
    else:
        raise AssertionError("IP socket opened")
left, right = socket.socketpair()
with left, right:
    left.sendall(b"a")
    assert right.recv(1) == b"a"
"""
    subprocess.run([sys.executable, "-I", "-c", script], check=True, timeout=5)


def test_pinned_file_identifiers_detect_wrong_content(tmp_path):
    path = tmp_path / "file"
    path.write_bytes(b"source")
    verify_file(path, 6, hashlib.sha256(b"source").hexdigest())
    git_blob = hashlib.sha1(b"blob 6\0source", usedforsecurity=False).hexdigest()
    verify_file(path, 6, git_blob)
    path.write_bytes(b"edited")
    with pytest.raises(ValueError, match="incorrect digest"):
        verify_file(path, 6, git_blob)


def test_supervisor_death_releases_child_and_recovers_gpu(tmp_path, monkeypatch):
    import select

    program = """
import asyncio
import runpy
import sys
from pathlib import Path
from support_ai.local_ml.assets import Assets
from support_ai.local_ml.ownership import GpuLock

async def main():
    tests = runpy.run_path(sys.argv[1])
    root = Path(sys.argv[2])
    owner = GpuLock(root, tests["UUID"])
    owner.acquire()
    lane = tests["FakeLane"](Assets(root, root), owner)
    await lane.start_child("mizan")
    print(lane.child.process.pid, flush=True)
    await asyncio.Event().wait()

asyncio.run(main())
"""
    with subprocess.Popen(
        [sys.executable, "-I", "-c", program, __file__, str(tmp_path)],
        stdout=subprocess.PIPE,
        text=True,
    ) as parent:
        try:
            assert select.select([parent.stdout], [], [], 5)[0], "fake parent startup timed out"
            child = int(parent.stdout.readline().strip())
            assert process_start(child) is not None
            challenger = GpuLock(tmp_path, UUID)
            with pytest.raises(BlockingIOError):
                challenger.acquire()
        finally:
            parent.kill()
            parent.wait(timeout=5)
    deadline = time.monotonic() + 3
    while process_start(child) is not None:
        assert time.monotonic() < deadline, "orphaned model child survived supervisor death"
        time.sleep(0.01)
    monkeypatch.setattr(ownership, "gpu_processes", lambda _: {child})
    with pytest.raises(RuntimeError, match="still owns GPU resources"):
        challenger.acquire()
    assert challenger.journal.is_file()
    monkeypatch.setattr(ownership, "gpu_processes", lambda _: set())
    challenger.acquire()
    try:
        assert not challenger.journal.exists()
    finally:
        challenger.close()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("first_error", "expected_modes"),
    [
        ("asr_cuda_load_oom", ["taraneh", "taraneh_int8", "taraneh_nf4"]),
        ("asr_cuda_decode_oom", ["taraneh", "taraneh_cuda_small", "taraneh_int8", "taraneh_nf4"]),
    ],
)
async def test_cpu_fallback_requires_exhausting_supported_gpu_modes(
    runtime, monkeypatch, first_error, expected_modes
):
    from support_ai.local_ml.wire import Success

    path, runner, _ = runtime
    cuda_calls = []
    cpu_calls = []

    async def cuda(mode, work):
        cuda_calls.append(mode)
        return Failure(code=first_error if len(cuda_calls) == 1 else "asr_quantization_unavailable")

    async def cpu(mode, work):
        cpu_calls.append(mode)
        return Success(
            data={
                "device": "cpu",
                "precision": "fp32",
                "segments": [],
                "disposition": "no_speech",
                "load_seconds": 0.1,
                "inference_seconds": 0.1,
                "peak_allocated_bytes": None,
                "peak_reserved_bytes": None,
            }
        )

    monkeypatch.setattr(runner.gpu_lane, "run", cuda)
    monkeypatch.setattr(runner.cpu_lane, "run", cpu)
    request = audio_request(b"audio")
    result = await asyncio.to_thread(call, path, request, audio=io.BytesIO(b"audio"))
    assert result["device"] == "cpu"
    assert cuda_calls == expected_modes and cpu_calls == ["taraneh_cpu"]
    assert len(result["fallback"]) == len(expected_modes)
    assert not list(runner.spool.iterdir())


@pytest.mark.asyncio
async def test_incomplete_fallback_does_not_change_next_request_mode(runtime, monkeypatch):
    from support_ai.local_ml.wire import Success

    path, runner, _ = runtime
    modes = []

    async def fake(mode, work):
        modes.append(mode)
        if mode == "taraneh":
            return Failure(code="asr_cuda_load_oom")
        cpu = mode == "taraneh_cpu"
        return Success(
            data={
                "device": "cpu" if cpu else "cuda",
                "precision": "fp32" if cpu else "int8",
                "segments": [],
                "disposition": "incomplete",
                "reason": "asr_decoder_exhausted",
                "load_seconds": 0.1,
                "inference_seconds": 0.1,
                "peak_allocated_bytes": None if cpu else 1,
                "peak_reserved_bytes": None if cpu else 2,
            }
        )

    monkeypatch.setattr(runner.gpu_lane, "run", fake)
    monkeypatch.setattr(runner.cpu_lane, "run", fake)
    for _ in range(2):
        result = await asyncio.to_thread(
            call, path, audio_request(b"audio"), audio=io.BytesIO(b"audio")
        )
        assert result["disposition"] == "incomplete"
        assert runner.asr_mode == "taraneh"
    assert modes == ["taraneh", "taraneh_int8", "taraneh_nf4", "taraneh_cpu"] * 2


@pytest.mark.asyncio
async def test_cancellation_leaves_reap_running_until_driver_clear(runtime, monkeypatch):
    import threading

    path, runner, owner = runtime
    await asyncio.to_thread(call, path, classification())
    old_pid = runner.gpu_lane.child.process.pid
    original_recover = owner.recover
    started, release = threading.Event(), threading.Event()

    def delayed_recover():
        started.set()
        assert release.wait(2)
        original_recover()

    monkeypatch.setattr(owner, "recover", delayed_recover)
    stopping = asyncio.create_task(runner.gpu_lane.stop_child())
    try:
        assert await asyncio.to_thread(started.wait, 1)
        stopping.cancel()
        with pytest.raises(asyncio.CancelledError):
            await stopping
        assert process_start(old_pid) is None
        assert not runner.gpu_lane.cleanup.done()
        queued = asyncio.create_task(asyncio.to_thread(call, path, classification()))
        await asyncio.sleep(0.02)
        assert not queued.done()
    finally:
        release.set()
    result = await queued
    assert result["pid"] != old_pid


@pytest.mark.parametrize("fault", [None, "cache_escape", "shard_index", "release_script"])
def test_assets_verify_pinned_allowlist_and_links(tmp_path, monkeypatch, fault):
    from support_ai.local_ml import assets

    hub, view = tmp_path / "hub", tmp_path / "view"
    view.mkdir()
    taraneh = hub / "models--areffarhadi--Taraneh-WLarge" / "snapshots" / assets.TARANEH_REVISION
    mizan = hub / "models--Nimruz--Mizan-v3-3B" / "snapshots" / assets.MIZAN_REVISION
    taraneh.mkdir(parents=True)
    mizan.mkdir(parents=True)

    shard = "model-00001-of-00001.safetensors"
    index = "model.safetensors.index.json"
    script = "joint_schema_model.py"
    weight_map = {"weights": "unlisted.safetensors" if fault == "shard_index" else shard}
    index_bytes = json.dumps({"weight_map": weight_map}).encode()
    script_bytes = b"def load(): pass\n"

    def digest(raw):
        return len(raw), hashlib.sha256(raw).hexdigest()

    monkeypatch.setattr(
        assets, "TARANEH_FILES", {shard: digest(b"test"), index: digest(index_bytes)}
    )
    monkeypatch.setattr(assets, "MIZAN_FILES", {script: digest(script_bytes)})
    monkeypatch.setattr(
        assets,
        "MIZAN_LOADER_SHA256",
        "0" * 64 if fault == "release_script" else digest(script_bytes)[1],
    )
    cached = (tmp_path if fault == "cache_escape" else taraneh.parents[1] / "blobs") / "weights"
    cached.parent.mkdir(exist_ok=True)
    cached.write_bytes(b"test")
    (taraneh / shard).symlink_to(cached)
    (taraneh / index).write_bytes(index_bytes)
    (taraneh / "unapproved.py").write_text("unapproved")
    (mizan / script).write_bytes(script_bytes)

    if fault is None:
        verified = assets.verify_assets(hub, view)
        assert {path.name for path in verified.taraneh.iterdir()} == {shard, index}
        assert (verified.taraneh / shard).resolve() == cached
        assert (verified.mizan / script).read_bytes() == script_bytes
    else:
        errors = {
            "cache_escape": "unexpected cache link",
            "shard_index": "does not match its pinned shards",
            "release_script": "incorrect digest",
        }
        with pytest.raises(ValueError, match=errors[fault]):
            assets.verify_assets(hub, view)


@pytest.mark.asyncio
async def test_real_child_protocol_loads_once_and_returns_typed_model_errors(tmp_path, monkeypatch):
    import socket

    from support_ai.local_ml import child

    loads = []

    def make_handler(mode, path):
        loads.append((mode, path))

        def handler(request, spool):
            if isinstance(request.body, Audio):
                assert spool == tmp_path / "pcm"
                raise ProviderError("asr_decode_oom", retryable=True)
            return {"segments": len(request.body.segments)}

        return handler

    monkeypatch.setattr(child, "make_handler", make_handler)
    channel, client = socket.socketpair()
    server = asyncio.create_task(child._serve(channel, "taraneh", tmp_path))
    reader, writer = await asyncio.open_unix_connection(sock=client)

    async def reply():
        return REPLY.validate_json(await asyncio.wait_for(read_frame(reader, REPLY_BYTES), 2))

    assert (await reply()).data == {"armed": True}
    try:
        work = [
            (audio_request(b"test"), tmp_path / "pcm"),
            (Request(deadline=time.monotonic() + 5, body=Health()), None),
            (classification(), None),
        ]
        for index, (request, spool) in enumerate(work):
            writer.write(
                frame(
                    child.Work(request=request, spool=str(spool) if spool else None), REQUEST_BYTES
                )
            )
            await writer.drain()
            result = await reply()
            if index < 2:
                assert isinstance(result, Failure)
                assert result.code == ("asr_decode_oom", "ml_protocol_error")[index]
                assert result.retryable is (index == 0)
            else:
                assert result.data == {"segments": 1}
    finally:
        writer.close()
        await writer.wait_closed()
        await asyncio.wait_for(server, 2)
    assert loads == [("taraneh", tmp_path)]
