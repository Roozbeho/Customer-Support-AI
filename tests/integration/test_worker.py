import os
from time import monotonic, sleep
from uuid import uuid4

import httpx
import pytest
from test_identity import _browser_token
from test_registration import sample_audio

pytestmark = [pytest.mark.m08, pytest.mark.integration]


@pytest.fixture(scope="module")
def worker_stack(infra):
    _, _, compose = infra
    if os.environ.get("SUPPORT_M08_WORKERS") != "1":
        pytest.skip("Requires the isolated live prefork worker gate")
    services = ("worker-audio", "worker-text", "worker-routing", "publisher", "maintenance")
    compose("up", "-d", "--wait", *services)
    try:
        yield infra
    finally:
        compose("stop", *services)


def test_never_claimed_dispatch_is_rearmed_without_new_event(infra):
    project, endpoint, compose = infra
    compose("stop", "worker-audio", "publisher", "maintenance")
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, _ = _send(client, project, endpoint, "single_logistics")
    source = r"""
import os
from datetime import timedelta
from uuid import UUID
from sqlalchemy import func, select, update
from support_ai.persistence.database import sync_engine
from support_ai.persistence.schema_v1 import outbox_events, processing_stages
from support_ai.settings import Settings
from support_ai.workflow import reconcile_work
engine = sync_engine(Settings())
job = UUID(os.environ["VERIFY_JOB"])
with engine.begin() as db:
    event = db.scalar(select(outbox_events.c.id).join(
        processing_stages, processing_stages.c.id == outbox_events.c.stage_id
    ).where(processing_stages.c.job_id == job))
    db.execute(update(outbox_events).where(outbox_events.c.id == event).values(
        confirmed_at=func.clock_timestamp() - timedelta(seconds=150)
    ))
assert reconcile_work(engine)[1] >= 1
with engine.connect() as db:
    record = db.execute(select(outbox_events).where(outbox_events.c.id == event)).one()
    assert record.confirmed_at is None and record.generation == 1
print("rearmed the same confirmed event")
"""
    result = compose(
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "-e",
        "VERIFY_JOB",
        "api",
        "python",
        "-",
        source=source,
        variables={"VERIFY_JOB": job},
    )
    assert "same confirmed event" in result


def test_live_prefork_validation_preserves_one_effect(worker_stack):
    project, endpoint, compose = worker_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        token = _browser_token(client, project, endpoint, "synthetic-admin")
        response = client.post(
            "/api/v1/calls",
            headers={
                "Authorization": f"Bearer {token}",
                "Idempotency-Key": str(uuid4()),
            },
            data={"recorded_at": "2026-11-27T12:00:00Z"},
            files={"audio": ("fixture.wav", sample_audio(), "audio/wav")},
        )
    assert response.status_code == 202
    job_id = response.json()["job_id"]
    database = project.replace("-", "_")
    query = """
SELECT s.state, count(DISTINCT a.id), count(DISTINCT p.event_id), count(DISTINCT o.id)
FROM processing_stages s
LEFT JOIN stage_attempts a ON a.stage_id=s.id
LEFT JOIN outbox_events o ON o.stage_id=s.id
LEFT JOIN processed_events p ON p.event_id=o.id
WHERE s.job_id=:'job'::uuid AND s.name='validate_audio' GROUP BY s.id;
"""

    def probe():
        return compose(
            "exec",
            "-T",
            "postgres",
            "psql",
            "-U",
            "postgres",
            "-d",
            database,
            "-At",
            "-v",
            f"job={job_id}",
            source=query,
        ).strip()

    deadline = monotonic() + 25
    while monotonic() < deadline:
        if probe() == "SUCCEEDED|1|1|1":
            break
        sleep(0.3)
    else:
        pytest.fail("Live worker did not commit validation and its processed marker.")
    log = compose("logs", "--tail=80", "worker-audio")
    assert "stage_succeeded" in log and "worker_process_ready" in log
    for service, processes in (("worker-text", 2), ("worker-routing", 1)):
        _until(
            lambda service=service, processes=processes: (
                compose("logs", "--tail=30", service).count('"worker_process_ready"') >= processes
            )
        )


def _send(client, project, endpoint, scenario):
    client.cookies.clear()
    token = _browser_token(client, project, endpoint, "synthetic-admin")
    auth = {"Authorization": f"Bearer {token}"}
    response = client.post(
        "/api/v1/calls",
        headers={**auth, "Idempotency-Key": str(uuid4())},
        data={"recorded_at": "2026-11-27T12:00:00Z", "scenario": scenario},
        files={"audio": ("fixture.wav", sample_audio(), "audio/wav")},
    )
    assert response.status_code == 202
    return response.json()["job_id"], auth


def _db(compose, project, query, job):
    return compose(
        "exec",
        "-T",
        "postgres",
        "psql",
        "-U",
        "postgres",
        "-d",
        project.replace("-", "_"),
        "-At",
        "-v",
        "ON_ERROR_STOP=1",
        "-v",
        f"job={job}",
        source=query,
    ).strip()


def _until(check, timeout=24):
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        value = check()
        if value:
            return value
        sleep(0.3)
    pytest.fail("Worker verification deadline elapsed")


@pytest.mark.e07
@pytest.mark.resilience
def test_killed_prefork_child_is_recovered_and_stale_commit_fenced(worker_stack):
    import json
    import subprocess

    project, endpoint, compose = worker_stack
    assert os.environ.get("SUPPORT_M02_ALLOW_FAULTS") == "1"
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, _ = _send(client, project, endpoint, "m08_crash")
    container = compose("ps", "-q", "worker-audio").strip()
    label = subprocess.check_output(
        [
            "docker",
            "inspect",
            "--format",
            '{{index .Config.Labels "com.docker.compose.project"}}',
            container,
        ],
        text=True,
        timeout=5,
    ).strip()
    assert label == project

    def child():
        for line in compose("logs", "--tail=60", "worker-audio").splitlines():
            _, _, payload = line.partition(" | ")
            if '"worker_fault_ready"' in payload:
                record = json.loads(payload)
                if record["job_id"] == job:
                    return int(record["pid"])
        return None

    pid = _until(child, 12)
    assert pid > 1
    compose("exec", "-T", "worker-audio", "sh", "-c", 'kill -KILL "$1"', "kill", str(pid))
    state = _db(
        compose,
        project,
        """
SELECT lease_token FROM processing_stages
WHERE job_id=:'job'::uuid AND name='validate_audio' AND state='RUNNING';
""",
        job,
    )
    assert state
    _db(
        compose,
        project,
        """
UPDATE processing_stages SET lease_expires_at=clock_timestamp() - interval '1 sec'
WHERE job_id=:'job'::uuid AND name='validate_audio' AND state='RUNNING';
""",
        job,
    )
    _until(
        lambda: (
            _db(
                compose,
                project,
                """
SELECT state, generation, attempt_count FROM processing_stages
WHERE job_id=:'job'::uuid AND name='validate_audio';
""",
                job,
            )
            == "SUCCEEDED|2|2"
        )
    )
    source = """
import os
from sqlalchemy import select
from support_ai.events import StageEvent
from support_ai.persistence.database import sync_engine
from support_ai.persistence.schema_v1 import outbox_events, processing_stages, processing_jobs
from support_ai.settings import Settings
from support_ai.workflow import Lease, finish
from uuid import UUID
engine = sync_engine(Settings())
job = UUID(os.environ["VERIFY_JOB"])
with engine.connect() as db:
    row = db.execute(select(outbox_events.c.envelope, processing_jobs.c.audio_id)
        .join(processing_stages, processing_stages.c.id == outbox_events.c.stage_id)
        .join(processing_jobs, processing_jobs.c.id == processing_stages.c.job_id)
        .where(processing_stages.c.job_id == job,
               processing_stages.c.name == "validate_audio",
               outbox_events.c.generation == 1)).one()
lease = Lease(StageEvent.model_validate(row.envelope), "validate_audio",
              UUID(os.environ["VERIFY_LEASE"]), row.audio_id)
assert finish(engine, lease, {"stale": True}) == "stale"
print("Stale process outcome rejected")
"""
    result = compose(
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "-e",
        "VERIFY_JOB",
        "-e",
        "VERIFY_LEASE",
        "api",
        "python",
        "-",
        source=source,
        variables={"VERIFY_JOB": job, "VERIFY_LEASE": state},
    )
    assert "Stale process outcome rejected" in result


def test_authorized_retry_and_cancel_preserve_successful_artifact(worker_stack):
    project, endpoint, compose = worker_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, auth = _send(client, project, endpoint, "m08_retry")
        path = f"/api/v1/jobs/{job}"
        failed = _until(
            lambda: (
                result
                if (result := client.get(path, headers=auth).json())["state"] == "FAILED"
                else None
            )
        )
        retry = client.post(
            f"{path}/retry",
            headers={**auth, "Idempotency-Key": str(uuid4())},
            json={"expected_version": failed["version"], "reason": "synthetic retry"},
        )
        assert retry.status_code == 202
        _until(
            lambda: (
                _db(
                    compose,
                    project,
                    """
SELECT state, retry_epoch, attempt_count FROM processing_stages
WHERE job_id=:'job'::uuid AND name='validate_audio';
""",
                    job,
                )
                == "SUCCEEDED|1|1"
            )
        )
        current = client.get(path, headers=auth).json()
        headers = {**auth, "Idempotency-Key": str(uuid4())}
        body = {"expected_version": current["version"], "reason": "synthetic cancel"}
        cancel = client.post(f"{path}/cancel", headers=headers, json=body)
        assert cancel.status_code == 200 and cancel.json()["state"] == "CANCELLED"
        assert client.post(f"{path}/cancel", headers=headers, json=body).json() == cancel.json()
        stage = next(
            row
            for row in client.get(f"{path}/stages", headers=auth).json()
            if row["name"] == "validate_audio"
        )
        assert stage["state"] == "SUCCEEDED"


@pytest.mark.resilience
def test_live_prefork_soft_timeout_and_postcommit_ack_loss(worker_stack):
    project, endpoint, compose = worker_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        timed, _ = _send(client, project, endpoint, "m08_soft")
        ack_lost, _ = _send(client, project, endpoint, "m08_ack_loss")
    _until(
        lambda: (
            _db(
                compose,
                project,
                """
SELECT s.state, s.generation, s.attempt_count,
    EXISTS (SELECT 1 FROM stage_attempts a WHERE a.stage_id=s.id AND a.error_code='soft_timeout')
FROM processing_stages s WHERE s.job_id=:'job'::uuid AND s.name='validate_audio';
""",
                timed,
            )
            == "SUCCEEDED|2|2|t"
        ),
        timeout=70,
    )
    _until(
        lambda: (
            _db(
                compose,
                project,
                """
SELECT s.state, s.generation, s.attempt_count,
    (SELECT count(*) FROM processing_artifacts WHERE stage_id=s.id),
    (SELECT count(*) FROM processed_events p JOIN outbox_events o ON p.event_id=o.id
     WHERE o.stage_id=s.id)
FROM processing_stages s WHERE s.job_id=:'job'::uuid AND s.name='validate_audio';
""",
                ack_lost,
            )
            == "SUCCEEDED|1|1|1|1"
        )
    )
    assert (
        _db(
            compose,
            project,
            """
SELECT attempt_count FROM processing_stages
WHERE job_id=:'job'::uuid AND name='validate_audio';
""",
            ack_lost,
        )
        == "1"
    )


@pytest.mark.resilience
def test_poison_goes_to_private_quarantine_without_body_in_logs(worker_stack):
    _, _, compose = worker_stack
    secret = "synthetic-poison-" + uuid4().hex
    probe = """
import os
import time
import httpx
from kombu import Connection, Producer
from sqlalchemy.engine import make_url
from support_ai.settings import Settings

settings = Settings()
url = settings.rabbitmq_url.get_secret_value()
parts = make_url(url)
queue = f"/api/queues/{parts.database}/support.q.quarantine"
with httpx.Client(
    base_url="http://rabbitmq:15672", auth=(parts.username, parts.password), timeout=5,
) as client:
    before = client.get(queue).json()["messages"]
    with Connection(url, transport_options={"confirm_publish": True}) as connection:
        Producer(connection).publish(
            os.environ["VERIFY_POISON"], exchange="support.jobs", routing_key="audio",
            headers={"task":"support_ai.unknown_fixture","id":os.environ["VERIFY_POISON"]},
            content_type="application/json", content_encoding="utf-8", mandatory=True,
        )
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if client.get(queue).json()["messages"] > before:
            break
        time.sleep(0.3)
    else:
        raise RuntimeError("Quarantine counter did not advance")
"""
    compose(
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "-e",
        "VERIFY_POISON",
        "api",
        "python",
        "-",
        source=probe,
        variables={"VERIFY_POISON": secret},
    )
    log = compose("logs", "--tail=80", "worker-audio")
    assert "delivery_rejected" in log and "unknown_task" in log
    assert secret not in log


@pytest.mark.resilience
def test_hard_timeout_replaces_worker_then_recovers(worker_stack):
    import json

    project, endpoint, compose = worker_stack
    assert os.environ.get("SUPPORT_M02_ALLOW_FAULTS") == "1"
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, _ = _send(client, project, endpoint, "m08_hard")

    def gone():
        log = compose("logs", "--tail=90", "worker-audio")
        for line in log.splitlines():
            _, _, payload = line.partition(" | ")
            if '"worker_fault_ready"' in payload:
                entry = json.loads(payload)
                if entry["job_id"] == job:
                    return (
                        compose(
                            "exec",
                            "-T",
                            "worker-audio",
                            "sh",
                            "-c",
                            'if kill -0 "$1" 2>/dev/null; then echo active; else echo exited; fi',
                            "probe",
                            str(entry["pid"]),
                        ).strip()
                        == "exited"
                    )
        return False

    _until(gone, timeout=60)
    assert (
        _db(
            compose,
            project,
            """
SELECT state, generation FROM processing_stages
WHERE job_id=:'job'::uuid AND name='validate_audio';
""",
            job,
        )
        == "RUNNING|1"
    )
    _db(
        compose,
        project,
        """
UPDATE processing_stages SET lease_expires_at=clock_timestamp() - interval '1 sec'
WHERE job_id=:'job'::uuid AND name='validate_audio';
""",
        job,
    )
    _until(
        lambda: (
            _db(
                compose,
                project,
                """
SELECT state, generation FROM processing_stages
WHERE job_id=:'job'::uuid AND name='validate_audio';
""",
                job,
            )
            == "SUCCEEDED|2"
        )
    )


@pytest.mark.resilience
def test_database_blackout_rejects_then_rearms_durable_work(worker_stack):
    project, endpoint, compose = worker_stack
    assert os.environ.get("SUPPORT_M02_ALLOW_FAULTS") == "1"
    compose("stop", "worker-audio", "maintenance")
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, _ = _send(client, project, endpoint, "single_logistics")
    _until(
        lambda: (
            _db(
                compose,
                project,
                """
SELECT (e.confirmed_at IS NOT NULL) FROM outbox_events e
JOIN processing_stages s ON s.id=e.stage_id
WHERE s.job_id=:'job'::uuid AND s.name='validate_audio';
""",
                job,
            )
            == "t"
        )
    )
    baseline = compose("logs", "--tail=200", "worker-audio").count('"database_unavailable"')
    compose("stop", "postgres")
    try:
        compose("up", "-d", "--no-deps", "worker-audio")
        _until(
            lambda: (
                compose("logs", "--tail=200", "worker-audio").count('"database_unavailable"')
                > baseline
            ),
            timeout=18,
        )
    finally:
        compose("up", "-d", "--wait", "postgres")
        compose("restart", "keycloak")
        compose("up", "-d", "--wait", "keycloak")
    assert (
        _db(
            compose,
            project,
            """
SELECT state, generation, attempt_count FROM processing_stages
WHERE job_id=:'job'::uuid AND name='validate_audio';
""",
            job,
        )
        == "QUEUED|1|0"
    )
    _db(
        compose,
        project,
        """
UPDATE outbox_events e SET confirmed_at=clock_timestamp() - interval '121 sec'
FROM processing_stages s WHERE e.stage_id=s.id AND s.job_id=:'job'::uuid;
""",
        job,
    )
    compose("up", "-d", "--no-deps", "maintenance")
    _until(
        lambda: (
            _db(
                compose,
                project,
                """
SELECT state, generation, attempt_count FROM processing_stages
WHERE job_id=:'job'::uuid AND name='validate_audio';
""",
                job,
            )
            == "SUCCEEDED|1|1"
        )
    )
