import os
import subprocess
from pathlib import Path

import pytest

pytestmark = [pytest.mark.m02, pytest.mark.integration]


def test_repeatable_private_bucket_initialization(infra):
    _, _, compose = infra
    for _ in range(2):
        assert "write synchronization verified" in compose("run", "--rm", "storage-sync")
        assert "effective public access block verified" in compose("run", "--rm", "storage-init")
    assert (
        compose(
            "exec",
            "-T",
            "postgres",
            "psql",
            "-U",
            "postgres",
            "-d",
            "filer",
            "-Atc",
            "SELECT to_regclass('public.filemeta') IS NOT NULL "
            "AND current_setting('synchronous_commit') = 'on' AND current_setting('fsync') = 'on'",
        ).strip()
        == "t"
    )


def test_storage_qualification_and_abrupt_restart(infra):
    project, _, compose = infra
    probe = Path(__file__).with_name("storage_probe.py").read_text()
    environment = {
        "STORAGE_BUCKET": project,
        **{
            f"STORAGE_{role}_SECRET": os.environ[f"SUPPORT_STORAGE_{role}"]
            for role in ("UPLOAD", "READ", "MAINT")
        },
    }

    def run_probe(mode):
        options = [arg for key in environment for arg in ("-e", key)]
        return compose(
            "run",
            "--rm",
            "--no-deps",
            "-T",
            *options,
            "api",
            "python",
            "-",
            mode,
            source=probe,
            variables=environment,
        )

    assert "compatibility checks passed" in run_probe("qualify")
    container = compose("ps", "-q", "seaweedfs").strip()
    scope = subprocess.check_output(
        [
            "docker",
            "inspect",
            "--format",
            '{{ index .Config.Labels "com.docker.compose.project" }}',
            container,
        ],
        text=True,
        timeout=5,
    ).strip()
    assert scope == project and os.environ.get("SUPPORT_M02_ALLOW_FAULTS") == "1"
    compose("kill", "-s", "SIGKILL", "seaweedfs")
    try:
        compose("up", "-d", "--wait", "seaweedfs")
        assert "digest and metadata retained" in run_probe("readback")
    finally:
        compose("start", "seaweedfs")
