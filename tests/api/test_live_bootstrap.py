import json
import os
import socket
import subprocess
import sys
from time import monotonic, sleep

import httpx
import pytest

pytestmark = [pytest.mark.m01, pytest.mark.api]


def test_live_startup_and_shutdown():
    with socket.socket() as candidate:
        candidate.bind(("127.0.0.1", 0))
        port = candidate.getsockname()[1]
    with subprocess.Popen(
        [sys.executable, "-m", "support_ai", "--port", str(port)],
        stderr=subprocess.PIPE,
        text=True,
    ) as server:
        try:
            with httpx.Client(
                base_url=f"http://127.0.0.1:{port}", timeout=1, trust_env=False
            ) as client:
                deadline = monotonic() + 8
                while monotonic() < deadline:
                    try:
                        response = client.get("/health/live")
                    except httpx.ConnectError:
                        assert server.poll() is None
                        sleep(0.05)
                    else:
                        break
                else:
                    pytest.fail("Uvicorn liveness deadline elapsed")
                assert response.json() == {"status": "ok"}
                assert client.get("/openapi.json").json()["info"]["version"] == "1.0.0"
        finally:
            server.terminate()
            _, logs = server.communicate(timeout=5)
    events = [json.loads(line)["event"] for line in logs.splitlines()]
    assert events == [
        "application_started",
        "request_completed",
        "request_completed",
        "application_stopped",
    ]


@pytest.mark.parametrize("variable", ["DATABASE_URL", "OIDC_ALLOWED_CLIENTS"])
def test_startup_with_invalid_environment_keeps_diagnostics_safe(variable):
    result = subprocess.run(
        [sys.executable, "-m", "support_ai"],
        env={**os.environ, f"SUPPORT_AI_{variable}": "invalid-sensitive-value"},
        capture_output=True,
        text=True,
        check=False,
        timeout=5,
    )
    assert result.returncode == 2
    assert [json.loads(line)["event"] for line in result.stderr.splitlines()] == [
        "invalid_configuration",
    ]
    assert "invalid-sensitive-value" not in result.stderr
