import hashlib
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from time import monotonic, sleep
from uuid import uuid4

import httpx
import pytest
from test_registration import sample_audio
from test_ticketing import _auth, _items, _post, _wait
from test_ticketing import ticket_stack as ticket_stack
from test_worker import _db, _until
from test_worker import worker_stack as worker_stack

pytestmark = [pytest.mark.integration, pytest.mark.e2e, pytest.mark.m13]


def _upload(client, auth, key, external, scenario="single_logistics"):
    return client.post(
        "/api/v1/calls",
        headers={**auth, "Idempotency-Key": key},
        data={
            "recorded_at": "2026-11-27T12:00:00Z",
            "external_call_id": external,
            "scenario": scenario,
        },
        files={"audio": ("end-to-end.wav", sample_audio(), "audio/wav")},
    )


@pytest.mark.e01
@pytest.mark.e15
def test_original_through_ticket(ticket_stack):
    project, endpoint, compose = ticket_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        auth = _auth(client, project, endpoint)
        result = _upload(client, auth, str(uuid4()), str(uuid4()))
        assert result.status_code == 202, result.text
        call, job = result.json()["call_id"], result.json()["job_id"]
        assert result.headers["location"].endswith(f"/{call}/processing-status")
        _wait(compose, project, job, "COMPLETED")
        recording = client.get(f"/api/v1/calls/{call}/audio", headers=auth)
        assert recording.content == sample_audio()
        digest = hashlib.sha256(recording.content).hexdigest()
        assert (
            _db(
                compose,
                project,
                """
SELECT a.sha256,
    (SELECT count(*) FROM outbox_events o JOIN processing_stages s ON s.id=o.stage_id
     WHERE s.job_id=j.id AND o.confirmed_at IS NOT NULL),
    (SELECT count(*) FROM transcripts x WHERE x.job_id=j.id AND x.synthetic),
    (SELECT count(*) FROM model_predictions p WHERE p.job_id=j.id),
    (SELECT count(*) FROM complaint_evidence e JOIN complaint_revisions r ON r.id=e.revision_id
     JOIN complaints c ON c.id=r.complaint_id WHERE c.job_id=j.id AND r.approved),
    (SELECT count(*) FROM audit_logs u WHERE u.correlation_id=j.correlation_id
        AND u.action='ticket.route')
FROM processing_jobs j JOIN audio_files a ON a.id=j.audio_id WHERE j.id=:'job'::uuid;
""",
                job,
            )
            == f"{digest}|6|1|1|1|1"
        )
        (ticket,) = _items(client, "tickets", auth, call_id=call)
        assert ticket["state"] == "OPEN"
        assert (
            _db(
                compose,
                project,
                """
            SELECT d.code FROM departments d JOIN department_assignments a ON a.department_id=d.id
            JOIN complaints c ON c.id=a.complaint_id
            WHERE c.job_id=:'job'::uuid AND a.role='PRIMARY' AND a.ended_at IS NULL;
        """,
                job,
            )
            == "logistics"
        )


@pytest.mark.e05
def test_four_authorized_uploads_and_replays(ticket_stack):
    project, endpoint, compose = ticket_stack
    users = ("synthetic-admin", "synthetic-reviewer", "synthetic-burst-1", "synthetic-burst-2")
    identity_headers = []
    with httpx.Client(base_url=endpoint, timeout=12, trust_env=False) as client:
        admin = _auth(client, project, endpoint)
        for username in users:
            auth = _auth(client, project, endpoint, username)
            me = client.get("/api/v1/users/me", headers=auth)
            if me.status_code == 403:
                enrolled = _post(
                    client,
                    "/api/v1/users",
                    admin,
                    {
                        "access_token": auth["Authorization"].split()[1],
                        "roles": ["support_manager"],
                    },
                )
                assert enrolled.status_code == 201, enrolled.text
            identity_headers.append(auth)
    barrier = Barrier(len(users))
    api = compose("ps", "-q", "api").strip()

    def memory_usage():
        return subprocess.check_output(
            ["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", api],
            text=True,
            timeout=12,
        ).strip()

    before_memory = memory_usage()

    def one(auth):
        key, external = str(uuid4()), str(uuid4())
        with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
            barrier.wait(timeout=10)
            started = monotonic()
            result = _upload(client, auth, key, external)
            deadline = monotonic() + 10
            retried = []
            while result.status_code in (409, 503) and monotonic() < deadline:
                retried.append(result.status_code)
                if retries := result.headers.get("retry-after"):
                    sleep(min(float(retries), 2))
                result = _upload(client, auth, key, external)
            assert result.status_code == 202, result.text
            accepted = monotonic()
            replay = _upload(client, auth, key, external)
            assert replay.status_code == 202 and replay.json() == result.json()
            conflict = _upload(client, auth, key, str(uuid4()))
            assert conflict.status_code == 409
            job = result.json()["job_id"]
            _wait(compose, project, job, "COMPLETED")
            health_start = monotonic()
            assert client.get("/health/live").status_code == 200
            return result.json(), {
                "accept_ms": round(1000 * (accepted - started), 2),
                "processing_observed_ms": round(1000 * (health_start - accepted), 2),
                "live_ms": round(1000 * (monotonic() - health_start), 2),
                "retry_statuses": retried,
            }

    with ThreadPoolExecutor(max_workers=len(users)) as pool:
        outcomes = list(pool.map(one, identity_headers))
    after_memory = memory_usage()
    assert len({result["job_id"] for result, _ in outcomes}) == 4
    for result, performance in outcomes:
        timing = _db(
            compose,
            project,
            """
SELECT round(extract(epoch FROM j.finished_at-j.created_at)*1000),
       round(extract(epoch FROM j.started_at-j.created_at)*1000)
FROM processing_jobs j WHERE j.id=:'job'::uuid;
""",
            result["job_id"],
        )
        performance["durable_job_ms"], performance["first_claim_ms"] = map(int, timing.split("|"))
        assert (
            _db(
                compose,
                project,
                """
SELECT (SELECT count(*) FROM processing_jobs p WHERE p.call_id=j.call_id),
       (SELECT count(*) FROM complaints c JOIN tickets t ON c.issue_id=t.issue_id
        WHERE c.job_id=j.id),
       (SELECT count(*) FROM notifications n JOIN tickets t ON n.ticket_id=t.id
        JOIN issues i ON i.id=t.issue_id WHERE i.call_id=j.call_id AND n.synthetic)
FROM processing_jobs j WHERE j.id=:'job'::uuid;
""",
                result["job_id"],
            )
            == "1|1|1"
        )
    print(
        "mock_burst "
        + json.dumps(
            {
                "requests": [measurement for _, measurement in outcomes],
                "api_memory_before": before_memory,
                "api_memory_after": after_memory,
                "audio_bytes_per_request": len(sample_audio()),
                "duplicates": 0,
            }
        )
    )


@pytest.mark.e06
@pytest.mark.resilience
def test_broker_outage_recovers_to_ticket(ticket_stack):
    assert os.environ.get("SUPPORT_M02_ALLOW_FAULTS") == "1"
    project, endpoint, compose = ticket_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        auth = _auth(client, project, endpoint)
        compose("stop", "rabbitmq")
        try:
            result = _upload(client, auth, str(uuid4()), str(uuid4()))
            assert result.status_code == 202, result.text
            job, call = result.json()["job_id"], result.json()["call_id"]
            assert (
                _db(
                    compose,
                    project,
                    """
                SELECT e.confirmed_at IS NULL FROM outbox_events e
                JOIN processing_stages s ON s.id=e.stage_id WHERE s.job_id=:'job'::uuid;
            """,
                    job,
                )
                == "t"
            )
        finally:
            compose("up", "-d", "--wait", "rabbitmq")
        _until(
            lambda: (
                _db(
                    compose,
                    project,
                    "SELECT state FROM processing_jobs WHERE id=:'job'::uuid;",
                    job,
                )
                == "COMPLETED"
            ),
            timeout=50,
        )
        assert len(_items(client, "tickets", auth, call_id=call)) == 1


@pytest.mark.e09
@pytest.mark.resilience
def test_s3_unavailable_leaves_no_logical_recording(ticket_stack):
    assert os.environ.get("SUPPORT_M02_ALLOW_FAULTS") == "1"
    project, endpoint, compose = ticket_stack
    external, key = str(uuid4()), str(uuid4())
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        auth = _auth(client, project, endpoint)
        compose("stop", "seaweedfs")
        try:
            response = _upload(client, auth, key, external)
            assert response.status_code == 503, response.text
            assert response.json()["error"]["code"] == "storage_unavailable"
            assert (
                _db(
                    compose,
                    project,
                    """
SELECT c.registered_at IS NULL, NOT EXISTS (SELECT 1 FROM audio_files a WHERE a.call_id=c.id),
       NOT EXISTS (SELECT 1 FROM processing_jobs p WHERE p.call_id=c.id)
FROM calls c WHERE c.external_call_id=:'job';
""",
                    external,
                )
                == "t|t|t"
            )
        finally:
            compose("up", "-d", "--wait", "seaweedfs", "s3")
            compose("run", "--rm", "storage-init")

        def retry_same_call():
            # Expire only this synthetic reservation without waiting two minutes.
            _db(
                compose,
                project,
                """
UPDATE upload_attempts u SET lease_expires_at=clock_timestamp()-interval '1 second'
FROM calls c WHERE c.id=u.call_id AND c.external_call_id=:'job' AND u.state='RESERVED';
""",
                external,
            )
            response = _upload(client, auth, key, external)
            if response.status_code == 503:
                assert response.json()["error"]["code"] == "storage_unavailable"
                return None
            assert response.status_code == 202, response.text
            return response.json()

        recovered = _until(retry_same_call, timeout=45)
        _wait(compose, project, recovered["job_id"], "COMPLETED")
        assert (
            _db(
                compose,
                project,
                """
SELECT count(DISTINCT c.id), count(DISTINCT a.id), count(DISTINCT j.id)
FROM calls c JOIN audio_files a ON a.call_id=c.id JOIN processing_jobs j ON j.call_id=c.id
WHERE c.external_call_id=:'job';
""",
                external,
            )
            == "1|1|1"
        )


@pytest.mark.e14
@pytest.mark.resilience
def test_restart_preserves_results_and_resumes_pending_work(ticket_stack):
    assert os.environ.get("SUPPORT_M02_ALLOW_FAULTS") == "1"
    project, endpoint, compose = ticket_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        auth = _auth(client, project, endpoint)
        accepted = _upload(client, auth, str(uuid4()), str(uuid4()))
        assert accepted.status_code == 202, accepted.text
        first = accepted.json()
        _wait(compose, project, first["job_id"], "COMPLETED")
        (original,) = _items(client, "tickets", auth, call_id=first["call_id"])
        compose("stop", "worker-audio", "publisher", "maintenance")
        queued = _upload(client, auth, str(uuid4()), str(uuid4()))
        assert queued.status_code == 202, queued.text
        compose("restart", "postgres", "seaweedfs", "rabbitmq", "redis")
        # Reconnect Keycloak's database pool and reapply safe storage startup checks.
        compose("restart", "keycloak", "api")
        compose(
            "up",
            "-d",
            "--wait",
            "postgres",
            "redis",
            "rabbitmq",
            "keycloak",
            "seaweedfs",
            "s3",
            "api",
            "edge",
            "publisher",
            "maintenance",
            "worker-audio",
            "worker-text",
            "worker-routing",
        )
        _wait(compose, project, queued.json()["job_id"], "COMPLETED")
        auth = _auth(client, project, endpoint)
        (retained,) = _items(client, "tickets", auth, call_id=first["call_id"])
        assert retained == original
        for path in ("transcripts", "complaints", "audio"):
            result = client.get(f"/api/v1/calls/{first['call_id']}/{path}", headers=auth)
            assert result.status_code == 200 and result.content


@pytest.mark.e08
@pytest.mark.resilience
def test_confirmed_event_redelivers_without_another_ticket(ticket_stack):
    assert os.environ.get("SUPPORT_M02_ALLOW_FAULTS") == "1"
    project, endpoint, compose = ticket_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        auth = _auth(client, project, endpoint)
        compose("stop", "publisher")
        try:
            result = _upload(client, auth, str(uuid4()), str(uuid4()))
            assert result.status_code == 202, result.text
            job = result.json()["job_id"]
            probe = """
import os
from support_ai.broker import publish
from support_ai.persistence.database import sync_engine
from support_ai.publisher import dispatch_one
from support_ai.settings import Settings

config = Settings()
assert config.test_project

def crash(url, event, queue):
    assert str(event.job_id) == os.environ['E08_JOB']
    publish(url, event, queue)
    os._exit(19)

dispatch_one(sync_engine(config), config.rabbitmq_url.get_secret_value(), send=crash)
raise SystemExit(20)
"""
            with pytest.raises(subprocess.CalledProcessError) as failure:
                compose("exec", "-T", "-e", f"E08_JOB={job}", "api", "python", "-", source=probe)
            assert failure.value.returncode == 19
            _until(
                lambda: (
                    _db(
                        compose,
                        project,
                        """
                SELECT s.state FROM processing_stages s
                WHERE s.job_id=:'job'::uuid AND s.name='validate_audio';
            """,
                        job,
                    )
                    == "SUCCEEDED"
                )
            )
            assert (
                _db(
                    compose,
                    project,
                    """
                SELECT e.published_attempts, e.confirmed_at IS NULL
                FROM outbox_events e JOIN processing_stages s ON s.id=e.stage_id
                WHERE s.job_id=:'job'::uuid AND s.name='validate_audio';
            """,
                    job,
                )
                == "1|t"
            )
            _db(
                compose,
                project,
                """
                UPDATE outbox_events e SET claim_until=clock_timestamp()-interval '1 second'
                FROM processing_stages s
                WHERE e.stage_id=s.id AND s.job_id=:'job'::uuid AND s.name='validate_audio';
            """,
                job,
            )
        finally:
            compose("up", "-d", "--wait", "publisher")
        _wait(compose, project, job, "COMPLETED")
        assert (
            _db(
                compose,
                project,
                """
            SELECT e.published_attempts, e.confirmed_at IS NOT NULL, s.attempt_count,
                   (SELECT count(*) FROM complaints c JOIN tickets t ON t.issue_id=c.issue_id
                    WHERE c.job_id=s.job_id)
            FROM outbox_events e JOIN processing_stages s ON s.id=e.stage_id
            WHERE s.job_id=:'job'::uuid AND s.name='validate_audio';
        """,
                job,
            )
            == "2|t|1|1"
        )
