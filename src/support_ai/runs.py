"""Creation of an immutable processing run and its first durable dispatch."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import insert
from sqlalchemy.orm import Session

from support_ai.events import StageEvent
from support_ai.persistence.schema_v1 import processing_jobs, processing_stages


def start_run(
    session: Session,
    *,
    call_id: UUID,
    audio_id: UUID,
    audio_sha256: str,
    policy_id: UUID,
    correlation_id: str,
    now: datetime,
    run_number: int = 1,
    parent_job_id: UUID | None = None,
) -> UUID:
    job, stage = uuid4(), uuid4()
    session.execute(
        insert(processing_jobs).values(
            id=job,
            call_id=call_id,
            audio_id=audio_id,
            policy_id=policy_id,
            run_number=run_number,
            parent_job_id=parent_job_id,
            state="QUEUED",
            pipeline_version="mock-v1",
            provider_bindings={
                "asr": "mock-v1",
                "decision": "mock-v1",
                "extraction": "mock-v1",
                "summary": "mock-v1",
            },
            audio_sha256=audio_sha256,
            correlation_id=correlation_id,
        )
    )
    session.execute(
        insert(processing_stages),
        [
            {
                "id": stage,
                "job_id": job,
                "name": "validate_audio",
                "state": "QUEUED",
                "generation": 1,
                "due_at": now,
                "error_code": None,
            },
            *(
                {
                    "id": uuid4(),
                    "job_id": job,
                    "name": name,
                    "state": state,
                    "generation": 0,
                    "due_at": None,
                    "error_code": skip,
                }
                for name, state, skip in (
                    ("preprocess", "SKIPPED", "optional_part2"),
                    ("diarize", "SKIPPED", "optional_part2"),
                    ("transcribe", "PENDING", None),
                    ("classify", "PENDING", None),
                    ("extract", "PENDING", None),
                    ("summarize", "PENDING", None),
                    ("route", "PENDING", None),
                )
            ),
        ],
    )
    event = StageEvent.first(call_id, job, stage, correlation_id, now)
    session.execute(event.outbox("audio"))
    return job
