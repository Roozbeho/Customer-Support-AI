"""Creation of an immutable processing run and its first durable dispatch."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import insert
from sqlalchemy.orm import Session

from support_ai.events import StageEvent
from support_ai.gapgpt import LEGACY_PROMPT_VERSION, MODEL, PROMPT_VERSION
from support_ai.local_ml.assets import MIZAN_REVISION, TARANEH_REVISION
from support_ai.persistence.schema_v1 import processing_jobs, processing_stages

REAL = "real-v1"
MOCK = "mock-v1"
REAL_BINDINGS = {
    "asr": f"taraneh-whisper-v2:{TARANEH_REVISION}",
    "decision": f"mizan-native-nf4-v2:{MIZAN_REVISION}",
    "extraction": f"gapgpt:{MODEL}:{PROMPT_VERSION}",
    "summary": f"gapgpt:{MODEL}:{PROMPT_VERSION}",
    "profile": "part2-reviewed-v2",
}
LEGACY_REAL_BINDINGS = {
    **REAL_BINDINGS,
    **dict.fromkeys(("extraction", "summary"), f"gapgpt:{MODEL}:{LEGACY_PROMPT_VERSION}"),
}
CUSTOMER_REAL_BINDINGS = {**REAL_BINDINGS, "gapgpt_export": "customer-full-transcript-v1"}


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
    mock: bool = True,
    gapgpt_customer_export: bool = False,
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
            pipeline_version=MOCK if mock else REAL,
            provider_bindings=(
                dict.fromkeys(("asr", "decision", "extraction", "summary"), MOCK)
                if mock
                else (CUSTOMER_REAL_BINDINGS if gapgpt_customer_export else REAL_BINDINGS)
            ),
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
