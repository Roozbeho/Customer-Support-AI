import io
import wave
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import httpx
import pytest
from test_identity import _browser_token

pytestmark = [pytest.mark.m07, pytest.mark.integration]


def sample_audio(seconds: float = 0.25):
    result = io.BytesIO()
    with wave.open(result, "wb") as wav:
        wav.setparams((1, 2, 8000, 0, "NONE", "uncompressed"))
        wav.writeframes(b"\0" * int(16000 * seconds))
    return result.getvalue()


def test_durable_registration_and_conflicting_replay(infra):
    project, endpoint, compose = infra
    path = "/api/v1/calls"
    blob = sample_audio()
    details = {"recorded_at": "2026-11-27T12:00:00Z", "external_call_id": str(uuid4())}
    files = {"audio": ("fixture.wav", blob, "audio/wav")}
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        assert client.post(path).status_code == 401
        token = _browser_token(client, project, endpoint, "synthetic-admin")
        auth = {"Authorization": f"Bearer {token}", "Idempotency-Key": str(uuid4())}
        initial = client.post(path, headers=auth, data=details, files=files)
        assert initial.status_code == 202
        data = initial.json()
        assert data["status"] == "queued"
        assert client.post(path, headers=auth, data=details, files=files).json() == data
        assert (
            client.post(
                path,
                headers=auth,
                data={**details, "recorded_at": "2026-11-26T12:00:00Z"},
                files=files,
            ).status_code
            == 409
        )
        other_key = {**auth, "Idempotency-Key": str(uuid4())}
        replay = client.post(path, headers=other_key, data=details, files=files)
        assert replay.status_code == 202 and replay.json() == data
        waiting = client.get(
            path + f"/{data['call_id']}/transcripts/segments",
            headers=auth,
            params={"job_id": data["job_id"]},
        )
        assert waiting.status_code == 200
        assert waiting.json() == {"items": [], "next_cursor": None, "transcript": None}
        assert client.get(path + f"/{data['call_id']}/audio", headers=auth).content == blob

    source = """
import os
from sqlalchemy import text
from support_ai.persistence.database import sync_engine
from support_ai.settings import Settings
with sync_engine(Settings()).connect() as db:
    result = db.execute(text(
        "SELECT c.registered_at IS NOT NULL, j.state, count(e.id) FROM calls c "
        "JOIN processing_jobs j ON j.call_id=c.id JOIN processing_stages s ON s.job_id=j.id "
        "JOIN outbox_events e ON e.stage_id=s.id WHERE c.id=:id GROUP BY c.id,j.id"
    ), {"id": os.environ["CHECK_CALL_ID"]}).one()
    assert result == (True, "QUEUED", 1)
print("registration committed with one durable outbox event")
"""
    output = compose(
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "-e",
        "CHECK_CALL_ID",
        "api",
        "python",
        "-",
        source=source,
        variables={"CHECK_CALL_ID": data["call_id"]},
    )
    assert "one durable outbox event" in output


@pytest.mark.e05
@pytest.mark.e2e
def test_concurrent_equivalent_uploads_converge(infra):
    project, endpoint, _ = infra
    path = "/api/v1/calls"
    upload = {"audio": ("fixture.wav", sample_audio(), "audio/wav")}
    body = {"recorded_at": "2026-11-27T12:00:00Z"}
    with httpx.Client(base_url=endpoint, timeout=10, trust_env=False) as client:
        token = _browser_token(client, project, endpoint, "synthetic-admin")
    common = {"Authorization": f"Bearer {token}", "Idempotency-Key": str(uuid4())}
    barrier = Barrier(2)

    def send(_):
        with httpx.Client(base_url=endpoint, timeout=20, trust_env=False) as client:
            barrier.wait(timeout=5)
            return client.post(path, headers=common, data=body, files=upload)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(send, range(2)))
    assert any(result.status_code == 202 for result in results)
    assert all(result.status_code in (202, 409) for result in results)
    winner = next(result.json() for result in results if result.status_code == 202)
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        assert client.post(path, headers=common, data=body, files=upload).json() == winner
        separate = client.post(
            path,
            headers={**common, "Idempotency-Key": str(uuid4())},
            data=body,
            files=upload,
        )
        assert separate.status_code == 202 and separate.json()["call_id"] != winner["call_id"]


def test_rabbitmq_confirm_and_mandatory_return(infra):
    _, _, compose = infra
    probe = """
from datetime import UTC, datetime
from uuid import uuid4
from support_ai.broker import PublishError, publish
from support_ai.events import StageEvent
from support_ai.settings import Settings
event = StageEvent.first(uuid4(), uuid4(), uuid4(), uuid4().hex, datetime.now(UTC))
url = Settings().rabbitmq_url.get_secret_value()
publish(url, event, "routing")
try:
    publish(url, event, "missing-binding")
except PublishError:
    pass
else:
    raise AssertionError("Unroutable mandatory publish was reported as successful")
print("Live RabbitMQ routed confirmation and mandatory return verified.")
"""
    assert "mandatory return verified" in compose("exec", "-T", "api", "python", "-", source=probe)


def test_broker_outage_keeps_accepted_upload_and_outbox(infra):
    import os
    import subprocess

    project, endpoint, compose = infra
    assert os.environ.get("SUPPORT_M02_ALLOW_FAULTS") == "1"
    container = compose("ps", "-q", "rabbitmq").strip()
    owner = subprocess.check_output(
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
    assert owner == project
    with httpx.Client(base_url=endpoint, timeout=12, trust_env=False) as client:
        token = _browser_token(client, project, endpoint, "synthetic-admin")
        compose("stop", "rabbitmq")
        try:
            response = client.post(
                "/api/v1/calls",
                headers={"Authorization": f"Bearer {token}", "Idempotency-Key": str(uuid4())},
                data={"recorded_at": "2026-11-27T12:00:00Z"},
                files={"audio": ("fixture.wav", sample_audio(), "audio/wav")},
            )
            assert response.status_code == 202
            job = response.json()["job_id"]
            probe = """
import os
from sqlalchemy import text
from support_ai.persistence.database import sync_engine
from support_ai.settings import Settings
with sync_engine(Settings()).connect() as db:
    ready = db.scalar(text(
        "SELECT confirmed_at IS NULL FROM outbox_events e "
        "JOIN processing_stages s ON s.id=e.stage_id WHERE s.job_id=:job"
    ), {"job": os.environ["CHECK_JOB_ID"]})
    assert ready is True
print("committed pending outbox during broker outage")
"""
            confirmed = compose(
                "run",
                "--rm",
                "--no-deps",
                "-T",
                "-e",
                "CHECK_JOB_ID",
                "api",
                "python",
                "-",
                source=probe,
                variables={"CHECK_JOB_ID": job},
            )
            assert "committed pending outbox" in confirmed
        finally:
            compose("up", "-d", "--wait", "rabbitmq")
    dispatch = """
import os
from sqlalchemy import text
from support_ai.persistence.database import sync_engine
from support_ai.publisher import dispatch_one
from support_ai.settings import Settings
config = Settings()
engine = sync_engine(config)
for _ in range(50):
    if not dispatch_one(engine, config.rabbitmq_url.get_secret_value()):
        break
with engine.connect() as db:
    sent = db.scalar(text(
        "SELECT confirmed_at IS NOT NULL FROM outbox_events e "
        "JOIN processing_stages s ON s.id=e.stage_id WHERE s.job_id=:job"
    ), {"job": os.environ["CHECK_JOB_ID"]})
assert sent is True
print("outage registration dispatched after recovery")
"""
    confirmed = compose(
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "-e",
        "CHECK_JOB_ID",
        "api",
        "python",
        "-",
        source=dispatch,
        variables={"CHECK_JOB_ID": job},
    )
    assert "dispatched after recovery" in confirmed


def test_broker_nack_is_not_recorded_as_confirmed(infra):
    _, _, compose = infra
    probe = r"""
from datetime import UTC, datetime
from urllib.parse import quote
from uuid import uuid4

import httpx
from sqlalchemy.engine import make_url
from support_ai.broker import PublishError, publish
from support_ai.events import EXCHANGE, StageEvent
from support_ai.settings import Settings

config = Settings()
assert config.test_project
url = config.rabbitmq_url.get_secret_value()
connection = make_url(url)
route = "m07-nack-" + uuid4().hex
vhost = quote(connection.database, safe="")
queue = f"/api/queues/{vhost}/{route}"
binding = f"/api/bindings/{vhost}/e/{EXCHANGE}/q/{route}"
with httpx.Client(base_url="http://rabbitmq:15672",
                  auth=(connection.username, connection.password), timeout=5) as client:
    made = client.put(queue, json={
        "durable": True, "arguments": {
            "x-queue-type": "quorum", "x-max-length": 1, "x-overflow": "reject-publish",
        },
    })
    made.raise_for_status()
    try:
        client.post(binding, json={"routing_key": route}).raise_for_status()
        publish(url, StageEvent.first(uuid4(), uuid4(), uuid4(), uuid4().hex, datetime.now(UTC)),
                route)
        rejected = False
        for _ in range(5):
            try:
                publish(url, StageEvent.first(uuid4(), uuid4(), uuid4(), uuid4().hex,
                                              datetime.now(UTC)), route)
            except PublishError:
                rejected = True
                break
        assert rejected, "Bound queue failed to send NACK on overflow"
    finally:
        client.delete(queue).raise_for_status()
print("Live RabbitMQ NACK on quorum overflow verified.")
"""
    result = compose("exec", "-T", "api", "python", "-", source=probe)
    assert "quorum overflow verified" in result


@pytest.mark.e08
@pytest.mark.resilience
def test_hard_exit_after_confirm_retains_same_outbox_event(infra):
    import os
    import subprocess

    _, _, compose = infra
    assert os.environ.get("SUPPORT_M02_ALLOW_FAULTS") == "1"
    probe = r"""
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4
from sqlalchemy import func, insert, select, update
from support_ai.broker import publish
from support_ai.catalog import MANUAL_SOURCE
from support_ai.events import StageEvent
from support_ai.persistence.database import sync_engine
from support_ai.persistence.schema_v1 import (
    audio_files, calls, outbox_events, policy_activation, processing_jobs,
    processing_stages, upload_attempts, user_roles,
)
from support_ai.publisher import dispatch_one
from support_ai.settings import Settings
from support_ai.storage_ops import Attempt

config = Settings()
assert config.test_project
engine = sync_engine(config)
url = config.rabbitmq_url.get_secret_value()
now = datetime.now(UTC)
recording, job, stage, correlation = uuid4(), uuid4(), uuid4(), uuid4().hex
with engine.begin() as db:
    actor = db.scalar(select(user_roles.c.user_id).where(user_roles.c.role_code == "super_admin")
                      .limit(1))
    call = db.scalar(insert(calls).values(source_id=MANUAL_SOURCE, owner_id=actor,
                     recorded_at=now).returning(calls.c.id))
    trial = Attempt.create(call, config.storage_bucket, "wav", now)
    db.execute(trial.reservation(now))
    db.execute(insert(audio_files).values(
        id=recording, call_id=call, attempt_id=trial.id, original_name="fixture.wav",
        mime_type="audio/wav", container="wav", codec="pcm", byte_count=100, duration_ms=100,
        channels=1, sample_rate=8000, sha256="a" * 64,
    ))
    policy = db.scalar(select(policy_activation.c.policy_id))
    db.execute(insert(processing_jobs).values(
        id=job, call_id=call, audio_id=recording, policy_id=policy, run_number=1,
        state="COMPLETED", pipeline_version="m07-test", provider_bindings={},
        audio_sha256="a" * 64, correlation_id=correlation,
    ))
    db.execute(insert(processing_stages).values(
        id=stage, job_id=job, name="validate_audio", state="QUEUED", generation=1,
    ))
    envelope = StageEvent.first(call, job, stage, correlation, now)
    db.execute(envelope.outbox("audio").values(available_at=now - timedelta(days=7)))

def crash_after_confirm(url, event, queue):
    assert event.event_id == envelope.event_id
    publish(url, event, queue)
    print(event.event_id, flush=True)
    os._exit(19)

dispatch_one(engine, url, send=crash_after_confirm)
raise SystemExit("Expected controlled process exit")
"""
    with pytest.raises(subprocess.CalledProcessError) as terminated:
        compose("run", "--rm", "--no-deps", "-T", "api", "python", "-", source=probe)
    assert terminated.value.returncode == 19
    event = terminated.value.output.strip()
    recovery = r"""
import os
from datetime import timedelta
from sqlalchemy import func, select, update
from support_ai.broker import publish
from support_ai.persistence.database import sync_engine
from support_ai.persistence.schema_v1 import outbox_events
from support_ai.publisher import dispatch_one
from support_ai.settings import Settings

config = Settings()
assert config.test_project
engine = sync_engine(config)
key = os.environ["CHECK_EVENT_ID"]
with engine.begin() as db:
    record = db.execute(select(outbox_events).where(outbox_events.c.id == key)).one()
    assert record.confirmed_at is None and record.claim_token and record.published_attempts == 1
    db.execute(update(outbox_events).where(outbox_events.c.id == key).values(
        claim_until=func.clock_timestamp() - timedelta(seconds=1),
    ))
def confirm_same_event(url, event, queue):
    assert str(event.event_id) == key
    publish(url, event, queue)
assert dispatch_one(engine, config.rabbitmq_url.get_secret_value(), send=confirm_same_event)
with engine.connect() as db:
    record = db.execute(select(outbox_events).where(outbox_events.c.id == key)).one()
    assert record.confirmed_at is not None and record.claim_token is None
    assert record.published_attempts == 2
print("Recovered and republished the same event after the confirmed crash.")
"""
    result = compose(
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "-e",
        "CHECK_EVENT_ID",
        "api",
        "python",
        "-",
        source=recovery,
        variables={"CHECK_EVENT_ID": event},
    )
    assert "same event after the confirmed crash" in result


@pytest.mark.e09
@pytest.mark.resilience
def test_database_finalization_failure_rolls_back_registration(infra):
    import os

    project, endpoint, compose = infra
    assert os.environ.get("SUPPORT_M02_ALLOW_FAULTS") == "1"
    operation = uuid4()
    marker = f"ui-{operation}"
    identifier = f"m07_fail_{operation.hex}"
    database = project.replace("-", "_")

    def sql(statement):
        return compose(
            "exec",
            "-T",
            "postgres",
            "psql",
            "-U",
            "postgres",
            "-v",
            "ON_ERROR_STOP=1",
            "-d",
            database,
            "-At",
            source=statement,
        )

    sql(f"""
        CREATE FUNCTION {identifier}() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM calls WHERE id = (NEW.envelope->>'call_id')::uuid
                    AND external_call_id = '{marker}'
            ) THEN RAISE EXCEPTION 'm07 isolated finalization fault'; END IF;
            RETURN NEW;
        END $$;
        CREATE TRIGGER {identifier} BEFORE INSERT ON outbox_events
            FOR EACH ROW EXECUTE FUNCTION {identifier}();
    """)
    try:
        with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
            token = _browser_token(client, project, endpoint, "synthetic-admin")
            response = client.post(
                "/api/v1/calls",
                headers={"Authorization": f"Bearer {token}", "Idempotency-Key": str(operation)},
                data={"recorded_at": "2026-11-27T12:00:00Z", "external_call_id": marker},
                files={"audio": ("fixture.wav", sample_audio(), "audio/wav")},
            )
            assert response.status_code == 500
            assert "finalization fault" not in response.text
            lookup = {"client_reference": marker}
            status_path = "/api/v1/calls/registration-status"
            headers = {"Authorization": f"Bearer {token}"}
            held = client.post(status_path + "/abandon", headers=headers, params=lookup)
            assert held.json() == {"status": "in_progress", "retry_after_seconds": 2}
            assert held.headers["Retry-After"] == "2"
        state = sql(f"""
            SELECT c.registered_at IS NULL,
                EXISTS (SELECT 1 FROM upload_attempts u WHERE u.call_id=c.id AND state='RESERVED'),
                EXISTS (SELECT 1 FROM audio_files a WHERE a.call_id=c.id),
                EXISTS (SELECT 1 FROM processing_jobs j WHERE j.call_id=c.id),
                EXISTS (SELECT 1 FROM outbox_events e WHERE e.envelope->>'call_id'=c.id::text)
            FROM calls c WHERE c.external_call_id='{marker}';
        """)
        assert state.strip() == "t|t|f|f|f"
        sql(f"""
            UPDATE upload_attempts SET lease_expires_at = clock_timestamp() - interval '1 second'
            WHERE call_id = (SELECT id FROM calls WHERE external_call_id = '{marker}');
        """)
        with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
            assert client.get(status_path, headers=headers, params=lookup).json() == {
                "status": "retryable",
            }
            assert client.post(status_path + "/abandon", headers=headers, params=lookup).json() == {
                "status": "abandoned",
            }
    finally:
        sql(f"DROP TRIGGER {identifier} ON outbox_events; DROP FUNCTION {identifier}();")


def test_abandonment_fences_late_uploads_and_preserves_a_racing_receipt(infra):
    project, endpoint, compose = infra
    path = "/api/v1/calls"
    audio = {"audio": ("fixture.wav", sample_audio(), "audio/wav")}
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        token = _browser_token(client, project, endpoint, "synthetic-admin")
        headers = {"Authorization": f"Bearer {token}"}

        def status(key):
            return client.get(
                path + "/registration-status",
                headers=headers,
                params={"client_reference": f"ui-{key}"},
            )

        def abandon(key):
            return client.post(
                path + "/registration-status/abandon",
                headers=headers,
                params={"client_reference": f"ui-{key}"},
            )

        def upload(key, reference=None):
            return client.post(
                path,
                headers={**headers, "Idempotency-Key": str(key)},
                data={
                    "recorded_at": "2026-03-19T10:00:00Z",
                    "external_call_id": reference or f"ui-{key}",
                },
                files=audio,
            )

        rejected_key = uuid4()
        assert status(rejected_key).status_code == 404
        assert abandon(rejected_key).json() == {"status": "abandoned"}
        assert abandon(rejected_key).json() == {"status": "abandoned"}
        assert status(rejected_key).json() == {"status": "abandoned"}
        for replay in (
            upload(rejected_key),
            upload(rejected_key, "changed-reference"),
            upload(uuid4(), f"ui-{rejected_key}"),
        ):
            assert replay.status_code == 409, replay.text
            assert replay.json()["error"]["code"] == "registration_abandoned"

        accepted_key = uuid4()
        accepted = upload(accepted_key)
        assert accepted.status_code == 202, accepted.text
        accepted_receipt = {"status": "accepted", "registration": accepted.json()}
        assert abandon(accepted_key).json() == accepted_receipt
        assert upload(accepted_key).json() == accepted.json()

        racing_key = uuid4()
        barrier = Barrier(2)

        def compete(operation):
            barrier.wait(timeout=10)
            return operation(racing_key)

        with ThreadPoolExecutor(max_workers=2) as pool:
            sent = pool.submit(compete, upload)
            closed = pool.submit(compete, abandon)
            sent_response = sent.result(timeout=20)
            close_response = closed.result(timeout=20)
        assert close_response.status_code == 200
        final = status(racing_key).json()
        if sent_response.status_code == 202:
            assert close_response.json()["status"] in {"accepted", "in_progress"}
            assert final == {"status": "accepted", "registration": sent_response.json()}
        else:
            assert sent_response.status_code == 409, sent_response.text
            assert close_response.json() == final == {"status": "abandoned"}

    output = compose(
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "-e",
        "REJECTED_REFERENCE",
        "-e",
        "ACCEPTED_CALL",
        "api",
        "python",
        "-",
        source="""
import os
from sqlalchemy import text
from support_ai.persistence.database import sync_engine
from support_ai.settings import Settings
with sync_engine(Settings()).connect() as db:
    assert db.scalar(text(
        "SELECT count(*) FROM calls WHERE external_call_id=:reference"
    ), {"reference": os.environ["REJECTED_REFERENCE"]}) == 0
    assert db.scalar(text(
        "SELECT count(*) FROM processing_jobs WHERE call_id=:call"
    ), {"call": os.environ["ACCEPTED_CALL"]}) == 1
print("expected durable registration effects")
""",
        variables={
            "REJECTED_REFERENCE": f"ui-{rejected_key}",
            "ACCEPTED_CALL": accepted.json()["call_id"],
        },
    )
    assert "expected durable registration effects" in output
