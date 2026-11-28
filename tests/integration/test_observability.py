import json
import os
from uuid import uuid4

import httpx
import pytest
from test_registration import sample_audio
from test_ticketing import _auth
from test_worker import _send, _until
from test_worker import worker_stack as worker_stack

pytestmark = [pytest.mark.integration, pytest.mark.security, pytest.mark.m12]


def _internal(compose, path):
    code = (
        "import urllib.request;"
        f"r=urllib.request.urlopen('http://127.0.0.1:8000{path}', timeout=6);"
        "print(r.read().decode())"
    )
    return compose("exec", "-T", "api", "python", "-c", code)


def test_internal_observability_and_sanitized_audit(worker_stack):
    project, endpoint, compose = worker_stack
    with httpx.Client(base_url=endpoint, timeout=10, trust_env=False) as client:
        job, auth = _send(client, project, endpoint, "single_logistics")
        route = f"/api/v1/jobs/{job}"
        _until(
            lambda: client.get(route, headers=auth).json()["state"] in ("COMPLETED", "NEEDS_REVIEW")
        )
        call = client.get(route, headers=auth).json()["call_id"]
        transcript_path = f"/api/v1/calls/{call}/transcripts"
        transcript = client.get(
            transcript_path,
            headers={**auth, "X-Request-ID": "a" * 32, "X-Forwarded-For": "192.0.2.66"},
        )
        assert transcript.status_code == 200
        assert transcript.headers["x-request-id"] != "a" * 32
        assert transcript.headers["cache-control"] == "private, no-store"
        audit = client.get(
            "/api/v1/audit-logs",
            headers=auth,
            params={
                "action": "transcript.read",
                "resource_id": call,
            },
        )
        assert audit.status_code == 200, audit.text
        (event,) = audit.json()["items"]
        assert event["correlation_id"] == transcript.headers["x-request-id"]
        assert "details" not in event
        assert client.get("/metrics", headers=auth).status_code == 404
        assert client.get("/health/dependencies", headers=auth).status_code == 404
        metrics = _internal(compose, "/metrics")
        assert "support_http_requests_total" in metrics
        assert "support_stage_attempts" in metrics and 'stage="route"' in metrics
        assert call not in metrics and job not in metrics
        health = json.loads(_internal(compose, "/health/dependencies"))
        assert all(
            health["dependencies"][name] == "ok"
            for name in ("postgres", "redis", "oidc", "storage")
        )
        logs = compose("logs", "--tail=300", "api", "worker-routing")
        assert auth["Authorization"] not in logs
        assert transcript.json()[0]["original_text"] not in logs
        assert transcript.headers["x-request-id"] in logs


def test_upload_rate_ttl_and_redis_outage_fail_closed_without_affecting_reads(infra):
    assert os.environ.get("SUPPORT_M02_ALLOW_FAULTS") == "1"
    project, endpoint, compose = infra
    with httpx.Client(base_url=endpoint, timeout=12, trust_env=False) as client:
        auth = _auth(client, project, endpoint)
        user = client.get("/api/v1/users/me", headers=auth).json()["id"]
        key = f"{project}:upload:{user}"
        headers = {**auth, "Idempotency-Key": str(uuid4())}
        path = "/api/v1/calls"
        # Admission runs before multipart parsing, so a malformed bounded body still increments.
        response = client.post(path, headers=headers)
        assert response.status_code in (400, 415, 422)
        ttl = int(compose("exec", "-T", "redis", "redis-cli", "TTL", key).strip())
        assert 0 < ttl <= 60
        compose("exec", "-T", "redis", "redis-cli", "SET", key, "60", "EX", "2")
        limited = client.post(path, headers=headers)
        assert limited.status_code == 429
        _until(lambda: compose("exec", "-T", "redis", "redis-cli", "EXISTS", key).strip() == "0")
        compose("stop", "redis")
        try:
            denied = client.post(
                path,
                headers=headers,
                files={"audio": ("private-fixture.wav", sample_audio(), "audio/wav")},
                data={"recorded_at": "2026-11-27T12:00:00Z"},
            )
            assert denied.status_code == 503
            assert denied.json()["error"]["code"] == "admission_unavailable"
            assert client.get("/api/v1/users/me", headers=auth).status_code == 200
            assert client.get("/health/ready").status_code == 200
        finally:
            compose("up", "-d", "--wait", "redis")


def test_json_limit_security_headers_and_cors(infra):
    project, endpoint, _ = infra
    with httpx.Client(base_url=endpoint, timeout=12, trust_env=False) as client:
        auth = _auth(client, project, endpoint)
        res = client.post(
            "/api/v1/customers",
            headers={
                **auth,
                "Idempotency-Key": str(uuid4()),
                "Content-Type": "application/json",
                "Origin": "https://disallowed.example",
            },
            content=iter((b" " * 40000, b" " * 40000)),
        )
        assert res.status_code == 413
        assert res.json()["error"]["code"] == "payload_too_large"
        assert res.headers.get_list("x-content-type-options") == ["nosniff"]
        assert "access-control-allow-origin" not in res.headers


def test_private_workers_and_append_only_audit(worker_stack):
    _, _, compose = worker_stack
    probe = """
import socket
from pathlib import Path
assert not Path('/run/secrets/storage-reader').exists()
assert not Path('/run/secrets/storage-uploader').exists()
for host in ('redis', 's3', 'seaweedfs'):
    try:
        socket.getaddrinfo(host, None)
    except socket.gaierror:
        pass
    else:
        raise AssertionError(f'Unexpected network access to {host}')
"""
    for service in ("worker-text", "worker-routing"):
        compose("exec", "-T", service, "python", "-", source=probe)
    audit = """
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from support_ai.persistence.database import sync_engine
from support_ai.settings import Settings

engine = sync_engine(Settings())
for command in ('UPDATE audit_logs SET action=action WHERE false',
                'DELETE FROM audit_logs WHERE false'):
    try:
        with engine.begin() as db:
            db.execute(text(command))
    except DBAPIError as failure:
        assert failure.orig.sqlstate == '42501'
    else:
        raise AssertionError('Expected append-only audit role')
"""
    compose("exec", "-T", "api", "python", "-", source=audit)
