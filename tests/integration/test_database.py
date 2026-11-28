import pytest

pytestmark = [pytest.mark.integration, pytest.mark.m03]


def test_schema_and_transactions(infra):
    _, _, compose = infra
    probe = """import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier
from uuid import uuid4

from psycopg import connect, errors
from psycopg.types.json import Jsonb

url = os.environ["SUPPORT_AI_DATABASE_URL"].replace("postgresql+psycopg", "postgresql")
source = uuid4()
customer = uuid4()
with connect(url, connect_timeout=3) as connection:
    assert connection.execute(
        "SELECT version_num FROM alembic_version"
    ).fetchone() == ("0004_ticketing",)
    with connection.transaction():
        connection.execute(
            "INSERT INTO ingest_sources (id, code) VALUES (%s, %s)", (source, str(source))
        )
        connection.execute(
            "INSERT INTO customers (id, source_id, display_name, metadata) "
            "VALUES (%s, %s, %s, %s)", (customer, source, "نمونهٔ فارسی", Jsonb({"key": "آزمایش"}))
        )
    name, created_at, metadata = connection.execute(
        "SELECT display_name, created_at, metadata FROM customers WHERE id=%s", (customer,)
    ).fetchone()
    assert (name, metadata) == ("نمونهٔ فارسی", {"key": "آزمایش"})
    assert created_at.tzinfo and created_at.utcoffset() == datetime.now(UTC).utcoffset()
    try:
        with connection.transaction():
            connection.execute(
                "INSERT INTO customers (source_id, display_name) VALUES (%s, 'invalid')", (uuid4(),)
            )
    except errors.ForeignKeyViolation:
        pass
    else:
        raise AssertionError("Accepted invalid foreign key")
    try:
        with connection.transaction():
            connection.execute(
                "UPDATE customers SET display_name='rollback' WHERE id=%s", (customer,)
            )
            raise RuntimeError("test rollback")
    except RuntimeError:
        pass
    assert connection.execute(
        "SELECT display_name FROM customers WHERE id=%s", (customer,)
    ).fetchone() == ("نمونهٔ فارسی",)

barrier = Barrier(2)
user = uuid4()
external_id = str(uuid4())
with connect(url, connect_timeout=3) as connection:
    connection.execute("INSERT INTO users (id, issuer, subject) VALUES (%s, %s, %s)",
                       (user, "https://issuer.invalid", str(user)))

def claim(_):
    try:
        with connect(url, connect_timeout=3, options="-c statement_timeout=5000") as db:
            barrier.wait(timeout=5)
            db.execute(
                "INSERT INTO calls (source_id, owner_id, customer_id, "
                "external_call_id, recorded_at) "
                "VALUES (%s, %s, %s, %s, now())", (source, user, customer, external_id)
            )
        return True
    except errors.UniqueViolation:
        return False

with ThreadPoolExecutor(max_workers=2) as executor:
    assert sum(executor.map(claim, range(2))) == 1
print("Schema, Persian/JSONB/UTC, rollback, FK and concurrent uniqueness verified.")
"""
    result = compose("exec", "-T", "api", "python", "-", source=probe)
    assert "concurrent uniqueness verified" in result


def test_database_readiness_through_nginx(infra):
    import httpx

    _, endpoint, _ = infra
    with httpx.Client(base_url=endpoint, timeout=6, trust_env=False) as client:
        response = client.get("/health/ready")
        assert response.status_code == 200
        assert response.json() == {"status": "ready"}


def test_immutable_history_and_database_owned_sessions(infra):
    _, _, compose = infra
    probe = """from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from support_ai.persistence.database import sync_engine, sync_sessions
from support_ai.settings import Settings

engine = sync_engine(Settings())
sessions = sync_sessions(engine)
try:
    with sessions.begin() as session:
        session.execute(text("INSERT INTO audit_logs (action, resource_type) "
                             "VALUES ('integration_probe', 'test')"))
    try:
        with sessions.begin() as session:
            session.execute(text("DELETE FROM audit_logs WHERE action = 'integration_probe'"))
    except DBAPIError as error:
        assert error.orig.sqlstate == "42501"
    else:
        raise AssertionError("Application role mutated an append-only table")
    assert engine.pool.checkedout() == 0
    with sessions() as session:
        assert session.scalar(text("SELECT current_setting('TimeZone')")) == "UTC"
        assert session.scalar(text("SELECT count(*) FROM audit_logs "
                                   "WHERE action = 'integration_probe'")) >= 1
    assert engine.pool.checkedout() == 0
finally:
    engine.dispose()
print("Audit role grants, rollback and connection release verified.")
"""
    result = compose("exec", "-T", "api", "python", "-", source=probe)
    assert "connection release verified" in result


def test_run_and_ticket_constraints(infra):
    _, _, compose = infra
    probe = """from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from support_ai.persistence.database import sync_engine, sync_sessions
from support_ai.settings import Settings

engine = sync_engine(Settings())
sessions = sync_sessions(engine)
digest = "a" * 64
with sessions.begin() as session:
    def returning(query, **parameters):
        return session.execute(text(query + " RETURNING id"), parameters).scalar_one()

    def rejects(kind, query, **parameters):
        try:
            with session.begin_nested():
                session.execute(text(query), parameters)
        except IntegrityError as error:
            assert error.orig.sqlstate == kind
        else:
            raise AssertionError("Expected PostgreSQL constraint failure")

    source = returning("INSERT INTO ingest_sources (code) VALUES (:code)", code=str(uuid4()))
    user = returning(
        "INSERT INTO users (issuer, subject) VALUES ('https://issuer.invalid', :subject)",
        subject=str(uuid4()),
    )
    call = returning(
        "INSERT INTO calls (source_id, owner_id, recorded_at) VALUES (:source, :user, now())",
        source=source, user=user,
    )
    other_call = returning(
        "INSERT INTO calls (source_id, owner_id, recorded_at) VALUES (:source, :user, now())",
        source=source, user=user,
    )
    attempt = returning(
        "INSERT INTO upload_attempts (call_id, bucket, object_key, lease_token, "
        "lease_expires_at, state) VALUES (:call, 'synthetic', :key, :token, now(), 'FINALIZED')",
        call=call, key=str(uuid4()), token=uuid4(),
    )
    audio_insert = (
        "INSERT INTO audio_files (call_id, attempt_id, original_name, mime_type, container, "
        "codec, byte_count, duration_ms, sample_rate, channels, sha256) "
        "VALUES (:call, :attempt, 'fixture.wav', 'audio/wav', 'wav', 'pcm', 100, 2, 8000, 1, :sha)"
    )
    rejects("23503", audio_insert, call=other_call, attempt=attempt, sha=digest)
    audio = returning(audio_insert, call=call, attempt=attempt, sha=digest)
    policy = returning(
        "INSERT INTO routing_policies (revision, snapshot) "
        "SELECT coalesce(max(revision), 0) + 1, '{}' FROM routing_policies"
    )
    job_insert = (
        "INSERT INTO processing_jobs (call_id, audio_id, policy_id, run_number, state, "
        "pipeline_version, provider_bindings, audio_sha256, correlation_id) "
        "VALUES (:call, :audio, :policy, :run, 'QUEUED', 'v1', '{}', :sha, :correlation)"
    )
    shared = dict(call=call, audio=audio, policy=policy, sha=digest, correlation=uuid4().hex)
    job = returning(job_insert, run=1, **shared)
    rejects("23505", job_insert, run=2, **shared)
    rejects(
        "23514",
        "INSERT INTO processing_stages (job_id, name, state) VALUES (:job, 'asr', 'RUNNING')",
        job=job,
    )
    issue = returning("INSERT INTO issues (call_id) VALUES (:call)", call=call)
    ticket_insert = (
        "INSERT INTO tickets (issue_id, priority, state) VALUES (:issue, :priority, 'OPEN')"
    )
    rejects("23514", ticket_insert, issue=issue, priority=6)
    first = returning(ticket_insert, issue=issue, priority=2)
    assert session.scalar(text("SELECT number FROM tickets WHERE id=:id"), {"id": first}) > 0
    rejects("23505", ticket_insert, issue=issue, priority=2)
    session.rollback()
print("Cross-call audio, active-run uniqueness, stage fence and ticket constraints verified.")
engine.dispose()
"""
    result = compose("exec", "-T", "api", "python", "-", source=probe)
    assert "ticket constraints verified" in result
