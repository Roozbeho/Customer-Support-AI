"""Reference-only dispatch envelopes shared by producers and consumers."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from sqlalchemy import Insert, insert

from support_ai.persistence.schema_v1 import outbox_events

Queue = Literal["audio", "text", "routing"]
TASK_NAME = "support_ai.process_stage"
EXCHANGE = "support.jobs"


class StageEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: Literal[1] = 1
    event_id: UUID
    stage_id: UUID
    job_id: UUID
    call_id: UUID
    generation: Annotated[int, Field(ge=1, strict=True)]
    correlation_id: Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")]
    causation_id: UUID | None = None
    created_at: AwareDatetime

    @classmethod
    def first(
        cls, call: UUID, job: UUID, stage: UUID, correlation_id: str, now: datetime
    ) -> "StageEvent":
        return cls(
            event_id=uuid4(),
            stage_id=stage,
            job_id=job,
            call_id=call,
            generation=1,
            correlation_id=correlation_id,
            created_at=now,
        )

    def outbox(self, queue: Queue) -> Insert:
        return insert(outbox_events).values(
            id=self.event_id,
            stage_id=self.stage_id,
            generation=self.generation,
            queue=queue,
            envelope=self.model_dump(mode="json"),
        )
