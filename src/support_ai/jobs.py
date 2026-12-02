"""Authorized job status, cancellation and manual retry."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import Select, delete, func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import Session

from support_ai.auth import CurrentPrincipal, Principal, load_principal
from support_ai.catalog import MANAGERS, Entity, Page, PageSize, _page
from support_ai.errors import COMMAND_ERRORS, ApiError, ErrorResponse
from support_ai.identity import IdempotencyKey
from support_ai.persistence.schema_v1 import (
    audit_logs,
    calls,
    capacity_slots,
    idempotency_keys,
    processing_jobs,
    processing_stages,
    stage_attempts,
    upload_attempts,
)
from support_ai.workflow import ACTIVE, schedule

router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])


class Job(Entity):
    call_id: UUID
    state: str
    run_number: int
    version: int
    error_code: str | None
    started_at: datetime | None
    finished_at: datetime | None


class Stage(Entity):
    name: str
    state: str
    generation: int
    retry_epoch: int
    attempt_count: int
    error_code: str | None
    due_at: datetime | None


class JobCommand(BaseModel):
    expected_version: int = Field(ge=1)
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=512)]


def _not_found() -> ApiError:
    return ApiError(404, "not_found", "Job not found.")


def _query(principal: Principal) -> Select[Any]:
    if principal.roles.isdisjoint(MANAGERS):
        principal.require("integration_service")
        return (
            select(processing_jobs)
            .join(calls)
            .where(
                calls.c.source_id.in_(principal.sources),
                calls.c.registered_at.is_not(None),
            )
        )
    return select(processing_jobs)


@router.get("")
async def list_jobs(
    request: Request,
    principal: CurrentPrincipal,
    state: str | None = None,
    call_id: UUID | None = None,
    cursor: str | None = None,
    limit: PageSize = 25,
) -> Page[Job]:
    query = _query(principal)
    if state is not None:
        query = query.where(processing_jobs.c.state == state.upper())
    if call_id is not None:
        query = query.where(processing_jobs.c.call_id == call_id)
    async with request.app.state.database() as session:
        return await _page(
            session,
            query,
            processing_jobs.c,
            Job,
            cursor=cursor,
            limit=limit,
            context=f"jobs:{principal.id}:{state}:{call_id}",
        )


@router.get("/{job_id}")
async def get_job(request: Request, principal: CurrentPrincipal, job_id: UUID) -> Job:
    async with request.app.state.database() as session:
        row = (
            (
                await session.execute(
                    _query(principal).where(
                        processing_jobs.c.id == job_id,
                    )
                )
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise _not_found()
        return Job.model_validate(row)


@router.get("/{job_id}/stages")
async def get_stages(
    request: Request,
    principal: CurrentPrincipal,
    job_id: UUID,
) -> list[Stage]:
    principal.require(*MANAGERS)
    async with request.app.state.database() as session:
        if not await session.scalar(
            select(processing_jobs.c.id).where(
                processing_jobs.c.id == job_id,
            )
        ):
            raise _not_found()
        rows = (
            await session.execute(
                select(processing_stages)
                .where(
                    processing_stages.c.job_id == job_id,
                )
                .order_by(processing_stages.c.created_at, processing_stages.c.id)
            )
        ).mappings()
        return [Stage.model_validate(row) for row in rows]


def _apply(
    session: Session,
    job: Any,
    state: Literal["retry", "cancel"],
    pending_cap: int,
) -> Job:
    now = session.execute(select(func.clock_timestamp())).scalar_one()
    rows = session.execute(
        select(processing_stages)
        .where(
            processing_stages.c.job_id == job.id,
        )
        .order_by(processing_stages.c.id)
        .with_for_update()
    ).all()
    if state == "cancel":
        if job.state not in ACTIVE:
            raise ApiError(409, "invalid_state", "This job cannot be cancelled.")
        session.execute(
            update(processing_stages)
            .where(
                processing_stages.c.job_id == job.id,
                processing_stages.c.state.not_in(("SUCCEEDED", "SKIPPED")),
            )
            .values(
                state="CANCELLED",
                due_at=None,
                lease_token=None,
                lease_expires_at=None,
                error_code="cancelled",
            )
        )
        tokens = [row.lease_token for row in rows if row.lease_token is not None]
        session.execute(
            update(stage_attempts)
            .where(stage_attempts.c.token.in_(tokens))
            .values(
                outcome="CANCELLED",
                finished_at=now,
                error_code="cancelled",
            )
        )
        changes = {"state": "CANCELLED", "finished_at": now, "error_code": "cancelled"}
    else:
        failed = [row for row in rows if row.state == "FAILED"]
        if job.state != "FAILED" or not failed or any(row.retry_epoch >= 2 for row in failed):
            raise ApiError(409, "invalid_state", "This job cannot be retried.")
        if session.scalar(
            select(processing_jobs.c.id).where(
                processing_jobs.c.call_id == job.call_id,
                processing_jobs.c.id != job.id,
                processing_jobs.c.state.in_((*ACTIVE, "NEEDS_REVIEW")),
            )
        ):
            raise ApiError(409, "active_run", "The call already has an active run.")
        active = session.execute(
            select(func.count())
            .select_from(processing_jobs)
            .where(
                processing_jobs.c.state.in_(ACTIVE),
            )
        ).scalar_one()
        reservations = session.execute(
            select(func.count())
            .select_from(upload_attempts)
            .where(
                upload_attempts.c.state == "RESERVED",
                upload_attempts.c.lease_expires_at > now,
            )
        ).scalar_one()
        if active + reservations >= pending_cap:
            raise ApiError(503, "capacity_exhausted", "Registration capacity is exhausted.")
        session.execute(
            update(processing_stages)
            .where(
                processing_stages.c.job_id == job.id,
                processing_stages.c.state == "SKIPPED",
                processing_stages.c.error_code == "failed_dependency",
            )
            .values(state="PENDING", error_code=None)
        )
        for row in failed:
            session.execute(
                update(processing_stages)
                .where(processing_stages.c.id == row.id)
                .values(
                    retry_epoch=row.retry_epoch + 1,
                    attempt_count=0,
                    error_code=None,
                )
            )
            schedule(
                session.connection(),
                job_id=job.id,
                call_id=job.call_id,
                stage_id=row.id,
                name=row.name,
                generation=row.generation + 1,
                correlation_id=job.correlation_id,
                now=now,
            )
        changes = {"state": "QUEUED", "finished_at": None, "error_code": None}
    updated = (
        session.execute(
            update(processing_jobs)
            .where(
                processing_jobs.c.id == job.id,
            )
            .values(**changes, version=job.version + 1)
            .returning(processing_jobs)
        )
        .mappings()
        .one()
    )
    return Job.model_validate(updated)


async def _command(
    request: Request,
    principal: Principal,
    job_id: UUID,
    data: JobCommand,
    key: str,
    action: Literal["retry", "cancel"],
) -> Job:
    principal.require(*MANAGERS)
    operation = f"job.{action}"
    digest = hashlib.sha256(
        json.dumps(
            [str(job_id), data.model_dump(mode="json")],
            sort_keys=True,
        ).encode()
    ).hexdigest()
    factory: async_sessionmaker[AsyncSession] = request.app.state.database
    async with factory.begin() as session:
        await session.execute(select(capacity_slots.c.singleton).with_for_update())
        current = await load_principal(session, principal.identity)
        current.require(*MANAGERS)
        scope = (
            idempotency_keys.c.operation == operation,
            idempotency_keys.c.key == key,
            idempotency_keys.c.principal_id == current.id,
        )
        replay = (await session.execute(select(idempotency_keys).where(*scope))).one_or_none()
        if replay is not None and replay.expires_at > datetime.now(UTC):
            if replay.fingerprint != digest:
                raise ApiError(409, "idempotency_conflict", "Command idempotency key conflicts.")
            return Job.model_validate(replay.result)
        if replay is not None:
            await session.execute(delete(idempotency_keys).where(*scope))
        call_id = await session.scalar(
            select(processing_jobs.c.call_id).where(
                processing_jobs.c.id == job_id,
            )
        )
        if call_id is None:
            raise _not_found()
        await session.execute(select(calls.c.id).where(calls.c.id == call_id).with_for_update())
        row = (
            await session.execute(
                select(processing_jobs)
                .where(
                    processing_jobs.c.id == job_id,
                )
                .with_for_update()
            )
        ).one()
        if row.version != data.expected_version:
            raise ApiError(409, "version_conflict", "Job was changed.")
        result = await session.run_sync(
            _apply,
            row,
            action,
            request.app.state.settings.pending_work_cap,
        )
        await session.execute(
            insert(idempotency_keys).values(
                operation=operation,
                key=key,
                principal_id=current.id,
                fingerprint=digest,
                fingerprint_version=1,
                result=result.model_dump(mode="json"),
                expires_at=datetime.now(UTC) + timedelta(hours=24),
            )
        )
        await session.execute(
            insert(audit_logs).values(
                action=operation,
                actor_id=current.id,
                resource_type="job",
                resource_id=job_id,
                correlation_id=request.state.request_id,
                details={"reason": data.reason},
            )
        )
        return result


@router.post("/{job_id}/cancel", responses=COMMAND_ERRORS)
async def cancel(
    request: Request,
    principal: CurrentPrincipal,
    job_id: UUID,
    data: JobCommand,
    idempotency_key: IdempotencyKey,
) -> Job:
    return await _command(request, principal, job_id, data, idempotency_key, "cancel")


@router.post(
    "/{job_id}/retry", status_code=202, responses={**COMMAND_ERRORS, 503: {"model": ErrorResponse}}
)
async def retry(
    request: Request,
    principal: CurrentPrincipal,
    job_id: UUID,
    data: JobCommand,
    idempotency_key: IdempotencyKey,
) -> Job:
    return await _command(request, principal, job_id, data, idempotency_key, "retry")
