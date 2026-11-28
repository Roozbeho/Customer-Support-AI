"""Linux host process isolation for the dedicated model runtime."""

from __future__ import annotations

import ctypes
import errno
import os
import signal
import socket
from pathlib import Path

PR_SET_PDEATHSIG = 1
SCMP_ACT_ALLOW = 0x7FFF0000
SCMP_ACT_DENY = 0x00050000 | errno.EPERM
SCMP_CMP_NE = 1


class _Comparison(ctypes.Structure):
    _fields_ = [
        ("arg", ctypes.c_uint),
        ("op", ctypes.c_int),
        ("datum_a", ctypes.c_uint64),
        ("datum_b", ctypes.c_uint64),
    ]


def bind_to_parent(parent_pid: int) -> None:
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(PR_SET_PDEATHSIG, int(signal.SIGKILL), 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "could not arm parent-death signal")
    if os.getppid() != parent_pid:
        raise RuntimeError("supervisor has exited")


def deny_network() -> None:
    # The asynchronous runtime and its child channel require AF_UNIX socketpairs.
    lib = ctypes.CDLL("libseccomp.so.2")
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_rule_add_array.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_int,
        ctypes.c_uint,
        ctypes.POINTER(_Comparison),
    ]
    ctx = lib.seccomp_init(SCMP_ACT_ALLOW)
    if not ctx:
        raise RuntimeError("could not initialize network isolation")
    try:
        for name in (b"socket", b"socketpair", b"io_uring_setup"):
            syscall = lib.seccomp_syscall_resolve_name(name)
            comparison = (
                None
                if name == b"io_uring_setup"
                else _Comparison(0, SCMP_CMP_NE, socket.AF_UNIX, 0)
            )
            count = int(comparison is not None)
            if syscall < 0 or lib.seccomp_rule_add_array(
                ctx, SCMP_ACT_DENY, syscall, count, comparison
            ):
                raise RuntimeError("could not configure network isolation")
        if lib.seccomp_load(ctx):
            raise RuntimeError("could not enforce network isolation")
    finally:
        lib.seccomp_release(ctx)


def child_env(gpu_uuid: str | None) -> dict[str, str]:
    # Keep outbound credentials, proxy settings, and framework override variables out.
    return {
        "PATH": "/usr/bin:/bin",
        "HOME": str(Path.home()),
        "LANG": "C.UTF-8",
        "CUDA_DEVICE_ORDER": "PCI_BUS_ID",
        "CUDA_VISIBLE_DEVICES": gpu_uuid or "",
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "HF_HUB_DISABLE_TELEMETRY": "1",
        "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "OMP_NUM_THREADS": "2",
        "MKL_NUM_THREADS": "2",
        "TOKENIZERS_PARALLELISM": "false",
    }
