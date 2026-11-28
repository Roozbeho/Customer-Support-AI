"""PostgreSQL claims, fences, execution attempts and recovery."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from random import uniform
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy import Connection, Engine, and_, exists, func, insert, or_, select, update

from support_ai.events import Queue, StageEvent
from support_ai.persistence.schema_v1 import (
    audio_files,
    calls,
    outbox_events,
    processed_events,
    processing_artifacts,
    processing_jobs,
    processing_stages,
    stage_attempts,
    upload_attempts,
)
from support_ai.persistence.storage import (
    ObjectMetadata,
    ObjectReference,
    ObjectStorage,
    verify_object,
)

ACTIVE = ("QUEUED", "PROCESSING")
WORK_PENDING = ("QUEUED", "RUNNING", "RETRY_PENDING")
MAX_ATTEMPTS = 3
LEASE = timedelta(seconds=90)
UNCLAIMED = timedelta(seconds=120)
QUEUE_BY_STAGE: dict[str, Queue] = {
    "validate_audio": "audio",
    "transcribe": "audio",
    "classify": "text",
    "extract": "text",
    "summarize": "text",
    "route": "routing",
}


class InvalidEvent(Exception):
    """A delivery did not match a canonical database event."""


class StageError(Exception):
    def __init__(
        self, code: str, *, retryable: bool, partial: dict[str, object] | None = None
    ) -> None:
        super().__init__(code)
        self.code = code
        self.retryable = retryable
        self.partial = partial


def _queue(name: str, pipeline_version: str) -> Queue | None:
    if name == "classify" and pipeline_version == "real-v1":
        # A GPU queue wait cannot consume a text worker that must dispatch extraction.
        return "routing"
    return QUEUE_BY_STAGE.get(name)


@dataclass(frozen=True, slots=True)
class Lease:
    event: StageEvent
    name: str
    token: UUID
    audio: UUID
    attempt: int = 1


def _time(db: Connection) -> datetime:
    now: datetime = db.execute(select(func.clock_timestamp())).scalar_one()
    return now


def _later(now: datetime, attempt: int) -> datetime:
    return now + timedelta(seconds=min(60, 2 ** min(attempt, 6) + uniform(0, 1)))


def claim_stage(engine: Engine, event: StageEvent, queue: str) -> Lease | None:
    with engine.begin() as db:
        job = db.execute(
            select(processing_jobs)
            .where(
                processing_jobs.c.id == event.job_id,
                processing_jobs.c.call_id == event.call_id,
            )
            .with_for_update()
        ).one_or_none()
        if job is None:
            raise InvalidEvent()
        stage = db.execute(
            select(processing_stages)
            .where(
                processing_stages.c.id == event.stage_id,
                processing_stages.c.job_id == event.job_id,
            )
            .with_for_update()
        ).one_or_none()
        published = db.execute(
            select(outbox_events.c.envelope, outbox_events.c.queue).where(
                outbox_events.c.id == event.event_id,
                outbox_events.c.stage_id == event.stage_id,
                outbox_events.c.generation == event.generation,
            )
        ).one_or_none()
        if (
            stage is None
            or published is None
            or published.queue != queue
            or _queue(stage.name, job.pipeline_version) != queue
            or published.envelope != event.model_dump(mode="json")
        ):
            raise InvalidEvent()
        now = _time(db)
        if (
            job.state not in ACTIVE
            or stage.state != "QUEUED"
            or stage.generation != event.generation
            or stage.due_at is None
            or stage.due_at > now
            or stage.attempt_count >= MAX_ATTEMPTS
        ):
            return None
        token = uuid4()
        db.execute(
            update(processing_stages)
            .where(processing_stages.c.id == event.stage_id)
            .values(
                state="RUNNING",
                lease_token=token,
                lease_expires_at=now + LEASE,
                attempt_count=stage.attempt_count + 1,
            )
        )
        db.execute(
            insert(stage_attempts).values(
                stage_id=event.stage_id,
                generation=event.generation,
                token=token,
                epoch=stage.retry_epoch,
                attempt_number=stage.attempt_count + 1,
            )
        )
        if job.state == "QUEUED":
            db.execute(
                update(processing_jobs)
                .where(processing_jobs.c.id == event.job_id)
                .values(
                    state="PROCESSING",
                    started_at=job.started_at or now,
                    version=processing_jobs.c.version + 1,
                )
            )
        return Lease(event, stage.name, token, job.audio_id, stage.attempt_count + 1)


def renew(engine: Engine, lease: Lease) -> bool:
    with engine.begin() as db:
        db.execute(
            select(processing_jobs.c.id)
            .where(
                processing_jobs.c.id == lease.event.job_id,
            )
            .with_for_update()
        )
        db.execute(
            select(processing_stages.c.id)
            .where(
                processing_stages.c.id == lease.event.stage_id,
            )
            .with_for_update()
        )
        now = _time(db)
        changed = db.execute(
            update(processing_stages)
            .where(
                processing_stages.c.id == lease.event.stage_id,
                processing_stages.c.generation == lease.event.generation,
                processing_stages.c.state == "RUNNING",
                processing_stages.c.lease_token == lease.token,
                processing_stages.c.lease_expires_at > now,
            )
            .values(lease_expires_at=now + LEASE)
        )
        return changed.rowcount == 1


def _settle_if_failed(db: Connection, job_id: UUID, now: datetime) -> None:
    names = db.execute(
        select(processing_stages.c.state, processing_stages.c.error_code).where(
            processing_stages.c.job_id == job_id,
        )
    ).all()
    first_failure = next((row.error_code for row in names if row.state == "FAILED"), None)
    if first_failure is None or any(row.state in WORK_PENDING for row in names):
        return
    db.execute(
        update(processing_stages)
        .where(
            processing_stages.c.job_id == job_id,
            processing_stages.c.state == "PENDING",
        )
        .values(state="SKIPPED", error_code="failed_dependency")
    )
    db.execute(
        update(processing_jobs)
        .where(processing_jobs.c.id == job_id)
        .values(
            state="FAILED",
            finished_at=now,
            error_code=first_failure,
            version=processing_jobs.c.version + 1,
        )
    )


def _failure(
    db: Connection,
    stage: UUID,
    token: UUID,
    attempts: int,
    now: datetime,
    error: StageError,
) -> None:
    retry = error.retryable and attempts < MAX_ATTEMPTS
    db.execute(
        update(processing_stages)
        .where(processing_stages.c.id == stage)
        .values(
            state="RETRY_PENDING" if retry else "FAILED",
            error_code=error.code,
            due_at=_later(now, attempts) if retry else None,
            lease_token=None,
            lease_expires_at=None,
        )
    )
    db.execute(
        update(stage_attempts)
        .where(stage_attempts.c.token == token)
        .values(
            outcome="RETRY" if retry else "FAILED",
            finished_at=now,
            error_code=error.code,
        )
    )


def finish(
    engine: Engine,
    lease: Lease,
    result: dict[str, object] | StageError,
    *,
    project: Callable[[Connection, Lease, dict[str, object], UUID, datetime], None] | None = None,
) -> Literal["succeeded", "failed", "stale"]:
    event = lease.event
    with engine.begin() as db:
        if lease.name == "route":
            db.execute(select(calls.c.id).where(calls.c.id == event.call_id).with_for_update())
        job = db.execute(
            select(processing_jobs.c.state, processing_jobs.c.pipeline_version)
            .where(
                processing_jobs.c.id == event.job_id,
            )
            .with_for_update()
        ).one()
        stage = db.execute(
            select(processing_stages)
            .where(
                processing_stages.c.id == event.stage_id,
            )
            .with_for_update()
        ).one()
        now = _time(db)
        if (
            job.state not in ACTIVE
            or stage.state != "RUNNING"
            or stage.generation != event.generation
            or stage.lease_token != lease.token
            or stage.lease_expires_at <= now
        ):
            return "stale"
        db.execute(insert(processed_events).values(event_id=event.event_id))
        if isinstance(result, StageError):
            if result.partial is not None:
                db.execute(
                    insert(processing_artifacts).values(
                        stage_id=event.stage_id,
                        kind=f"partial_{event.generation}",
                        contract_version="2",
                        body=result.partial,
                        synthetic=False,
                        provenance={"error_code": result.code},
                    )
                )
            _failure(db, event.stage_id, lease.token, stage.attempt_count, now, result)
            _settle_if_failed(db, event.job_id, now)
            return "failed"
        artifact = uuid4()
        db.execute(
            insert(processing_artifacts).values(
                id=artifact,
                stage_id=event.stage_id,
                kind=lease.name,
                contract_version="2" if job.pipeline_version == "real-v1" else "1",
                body={key: value for key, value in result.items() if key != "_runtime"},
                synthetic=job.pipeline_version != "real-v1",
                provenance={
                    "event_id": str(event.event_id),
                    "correlation_id": event.correlation_id,
                    "provider": result.get("provenance"),
                    "execution_ms": result.get("execution_ms"),
                    **({"runtime": result["_runtime"]} if "_runtime" in result else {}),
                },
            )
        )
        db.execute(
            update(processing_stages)
            .where(processing_stages.c.id == event.stage_id)
            .values(
                state="SUCCEEDED",
                due_at=None,
                error_code=None,
                lease_token=None,
                lease_expires_at=None,
            )
        )
        db.execute(
            update(stage_attempts)
            .where(stage_attempts.c.token == lease.token)
            .values(
                outcome="SUCCEEDED",
                finished_at=now,
            )
        )
        if project is not None:
            project(db, lease, result, artifact, now)
        _settle_if_failed(db, event.job_id, now)
        return "succeeded"


def validate_recording(engine: Engine, storage: ObjectStorage, lease: Lease) -> dict[str, object]:
    if lease.name != "validate_audio":
        raise StageError("stage_handler_unavailable", retryable=False)
    with engine.connect() as db:
        audio = db.execute(
            select(
                audio_files.c.availability,
                audio_files.c.sha256,
                audio_files.c.byte_count,
                audio_files.c.mime_type,
                upload_attempts.c.bucket,
                upload_attempts.c.object_key,
            )
            .join(upload_attempts, upload_attempts.c.id == audio_files.c.attempt_id)
            .where(audio_files.c.id == lease.audio)
        ).one()
    if audio.availability != "AVAILABLE":
        raise StageError("recording_unavailable", retryable=False)
    metadata = ObjectMetadata(audio.byte_count, audio.mime_type, audio.sha256)
    verify_object(storage, ObjectReference(audio.bucket, audio.object_key), metadata)
    return {"audio_id": str(lease.audio), "sha256": audio.sha256, "byte_count": audio.byte_count}


def schedule(
    db: Connection,
    *,
    job_id: UUID,
    call_id: UUID,
    stage_id: UUID,
    name: str,
    generation: int,
    correlation_id: str,
    now: datetime,
    causation: UUID | None = None,
) -> None:
    db.execute(
        update(processing_stages)
        .where(processing_stages.c.id == stage_id)
        .values(
            state="QUEUED",
            generation=generation,
            due_at=now,
            lease_token=None,
            lease_expires_at=None,
        )
    )
    event = StageEvent(
        event_id=uuid4(),
        stage_id=stage_id,
        job_id=job_id,
        call_id=call_id,
        generation=generation,
        correlation_id=correlation_id,
        created_at=now,
        causation_id=causation,
    )
    version = db.scalar(
        select(processing_jobs.c.pipeline_version).where(processing_jobs.c.id == job_id)
    )
    queue = _queue(name, version or "")
    if queue is None:
        raise ValueError("unknown stage")
    db.execute(event.outbox(queue))


def reconcile_work(engine: Engine, *, limit: int = 30) -> tuple[int, int]:
    with engine.begin() as db:
        if not db.scalar(select(func.pg_try_advisory_xact_lock(481353, 5))):
            return 0, 0
        snapshot = _time(db)
        stages = processing_stages.c
        outbox = outbox_events.c
        actionable = or_(
            and_(stages.state == "RUNNING", stages.lease_expires_at <= snapshot),
            and_(stages.state == "RETRY_PENDING", stages.due_at <= snapshot),
            and_(
                stages.state == "QUEUED",
                exists(
                    select(outbox.id).where(
                        outbox.stage_id == stages.id,
                        outbox.generation == stages.generation,
                        outbox.confirmed_at <= snapshot - UNCLAIMED,
                    )
                ),
            ),
        )
        jobs = db.execute(
            select(processing_jobs)
            .where(
                processing_jobs.c.state.in_(ACTIVE),
                exists(
                    select(stages.id).where(
                        stages.job_id == processing_jobs.c.id,
                        actionable,
                    )
                ),
            )
            .order_by(processing_jobs.c.created_at, processing_jobs.c.id)
            .limit(limit)
            .with_for_update(skip_locked=True)
        ).all()
        recovered = rearmed = 0
        for job in jobs:
            candidates = db.execute(
                select(processing_stages)
                .where(
                    stages.job_id == job.id,
                    actionable,
                )
                .order_by(stages.id)
                .with_for_update()
            ).all()
            for stage in candidates:
                now = _time(db)
                if stage.state == "RUNNING" and stage.lease_expires_at <= now:
                    _failure(
                        db,
                        stage.id,
                        stage.lease_token,
                        stage.attempt_count,
                        now,
                        StageError("lease_expired", retryable=True),
                    )
                    recovered += 1
                elif stage.state == "RETRY_PENDING" and stage.due_at <= now:
                    schedule(
                        db,
                        job_id=job.id,
                        call_id=job.call_id,
                        stage_id=stage.id,
                        name=stage.name,
                        generation=stage.generation + 1,
                        correlation_id=job.correlation_id,
                        now=now,
                    )
                    recovered += 1
                elif stage.state == "QUEUED":
                    changed = db.execute(
                        update(outbox_events)
                        .where(
                            outbox.stage_id == stage.id,
                            outbox.generation == stage.generation,
                            outbox.confirmed_at <= now - UNCLAIMED,
                            or_(outbox.claim_until.is_(None), outbox.claim_until <= now),
                        )
                        .values(
                            confirmed_at=None, available_at=now, claim_token=None, claim_until=None
                        )
                    )
                    rearmed += changed.rowcount
            _settle_if_failed(db, job.id, _time(db))
    return recovered, rearmed
