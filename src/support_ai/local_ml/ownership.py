"""Host-wide GPU ownership and conservative process recovery."""

from __future__ import annotations

import fcntl
import json
import os
import re
import stat
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

from support_ai.local_ml.isolation import child_env

UUID_PATTERN = re.compile(r"GPU-[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}")


def _smi(*args: str) -> str:
    completed = subprocess.run(
        ["/usr/bin/nvidia-smi", *args],
        env=child_env(None),
        check=True,
        capture_output=True,
        text=True,
        timeout=5,
    )
    return completed.stdout.strip()


def gpu_uuid(index: int) -> str:
    uuid = _smi("-i", str(index), "--query-gpu=uuid", "--format=csv,noheader")
    if not UUID_PATTERN.fullmatch(uuid):
        raise ValueError("GPU index did not resolve to one physical NVIDIA GPU UUID")
    return uuid


def gpu_processes(uuid: str) -> set[int]:
    output = _smi("-i", uuid, "--query-compute-apps=pid", "--format=csv,noheader")
    return {int(line.strip()) for line in output.splitlines()}


def process_start(pid: int) -> int | None:
    try:
        raw = Path(f"/proc/{pid}/stat").read_text()
    except FileNotFoundError:
        return None
    fields = raw.rsplit(")", 1)[1].split()
    return None if fields[0] == "Z" else int(fields[19])


@dataclass(frozen=True)
class Owner:
    pid: int
    start: int


class GpuStillOwned(RuntimeError):
    """The driver or process table still reports the previous owner."""


class GpuLock:
    def __init__(self, root: Path, uuid: str) -> None:
        if not UUID_PATTERN.fullmatch(uuid):
            raise ValueError("invalid physical GPU UUID")
        self.uuid = uuid
        self.directory = root / f"support-ai-{uuid}"
        self.path = self.directory / "lock"
        self.journal = self.directory / "owner.json"
        self.fd: int | None = None

    def acquire(self) -> int:
        self.directory.mkdir(mode=0o700, exist_ok=True)
        metadata = self.directory.lstat()
        if (
            not stat.S_ISDIR(metadata.st_mode)
            or metadata.st_uid != os.getuid()
            or stat.S_IMODE(metadata.st_mode) != 0o700
        ):
            raise PermissionError("unsafe GPU lock directory")
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise PermissionError("unsafe GPU lock file")
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.recover()
        except BaseException:
            os.close(fd)
            raise
        self.fd = fd
        return fd

    def close(self) -> None:
        if self.fd is not None:
            # Never explicitly unlock. The child inherits the locked file description.
            os.close(self.fd)
            self.fd = None

    def _sync_directory(self) -> None:
        fd = os.open(self.directory, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def record(self, pid: int) -> None:
        if self.fd is None:
            raise RuntimeError("GPU lock is not held")
        start = process_start(pid)
        if start is None:
            raise ProcessLookupError("model child exited before ownership record")
        temp = self.directory / "owner.tmp"
        with temp.open("w") as target:
            json.dump(asdict(Owner(pid, start)), target)
            target.flush()
            os.fsync(target.fileno())
        temp.replace(self.journal)
        self._sync_directory()

    def recover(self) -> None:
        try:
            owner = Owner(**json.loads(self.journal.read_text()))
        except FileNotFoundError:
            return
        if (
            type(owner.pid) is not int
            or type(owner.start) is not int
            or min(owner.pid, owner.start) <= 0
        ):
            raise ValueError("invalid recorded GPU owner")
        if process_start(owner.pid) == owner.start or owner.pid in gpu_processes(self.uuid):
            raise GpuStillOwned("previous model child still owns GPU resources")
        self.journal.unlink()
        self._sync_directory()
