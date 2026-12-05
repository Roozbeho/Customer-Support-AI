"""Versioned support commands and their transaction-scoped replay bindings."""

import hashlib
import json
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Annotated, Any, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import Select, delete, exists, func, insert, select, text, update
from sqlalchemy.orm import Session

from support_ai.auth import CurrentPrincipal, Principal, forbidden, load_principal
from support_ai.catalog import MANAGERS, Code, _check_version
from support_ai.errors import COMMAND_ERRORS, ApiError, ErrorResponse
from support_ai.identity import IdempotencyKey
from support_ai.persistence.schema_v1 import (
    audio_files,
    audit_logs,
    calls,
    capacity_slots,
    department_assignments,
    departments,
    human_reviews,
    idempotency_keys,
    policy_activation,
    processing_jobs,
    ticket_status_history,
    tickets,
    upload_attempts,
    user_departments,
    user_roles,
    users,
)
from support_ai.runs import start_run
from support_ai.support_views import (
    Ticket,
    department_scope,
    missing,
    review_query,
    ticket_query,
)
from support_ai.workflow import ACTIVE

router = APIRouter(prefix="/api/v1", tags=["support commands"])
States = Literal[
    "OPEN", "ASSIGNED", "IN_PROGRESS", "WAITING_FOR_CUSTOMER", "RESOLVED", "CLOSED", "REJECTED"
]
Sequence: dict[str, set[States]] = {
    "OPEN": {"REJECTED"},
    "ASSIGNED": {"IN_PROGRESS", "REJECTED"},
    "IN_PROGRESS": {"WAITING_FOR_CUSTOMER", "RESOLVED"},
    "WAITING_FOR_CUSTOMER": {"IN_PROGRESS", "RESOLVED"},
    "RESOLVED": {"IN_PROGRESS", "CLOSED"},
}


class Versioned(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=1)
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=512)]


class Assignment(Versioned):
    assignee_id: UUID | None


class Transition(Versioned):
    state: States


class TicketPatch(Versioned):
    priority: int | None = Field(default=None, ge=1, le=5)
    primary: Code | None = None
    supporting: tuple[Code, ...] | None = Field(default=None, max_length=9)


class ReviewerAssignment(Versioned):
    reviewer_id: UUID | None


class ReprocessResult(BaseModel):
    call_id: UUID
    job_id: UUID
    parent_job_id: UUID
    status: Literal["queued"] = "queued"


def invalid_state() -> ApiError:
    return ApiError(409, "invalid_state", "This action is unavailable in the current state.")


async def command[T: BaseModel](
    request: Request,
    principal: Principal,
    resource_id: UUID,
    operation: str,
    model: type[T],
    data: Versioned,
    key: str | None,
    obtain: Callable[[Session, Principal], Any],
    apply: Callable[[Session, Principal, Any, datetime], T],
) -> T:
    fingerprint = hashlib.sha256(
        json.dumps([str(resource_id), data.model_dump(mode="json")], sort_keys=True).encode()
    ).hexdigest()
    resource = operation.split(".", 1)[0]
    async with request.app.state.database.begin() as session:
        if key is not None:
            await session.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(:binding, 0))"),
                {"binding": json.dumps([str(principal.id), operation, key])},
            )
        current = await load_principal(session, principal.identity)
        row = await session.run_sync(obtain, current)
        now = (await session.execute(select(func.clock_timestamp()))).scalar_one()
        scope = (
            idempotency_keys.c.principal_id == current.id,
            idempotency_keys.c.operation == operation,
            idempotency_keys.c.key == key,
        )
        if key is not None:
            replay = (await session.execute(select(idempotency_keys).where(*scope))).one_or_none()
            if replay is not None and replay.expires_at > now:
                if replay.fingerprint != fingerprint:
                    raise ApiError(
                        409, "idempotency_conflict", "Command idempotency key conflicts."
                    )
                return model.model_validate(replay.result)
            if replay is not None:
                await session.execute(delete(idempotency_keys).where(*scope))
        _check_version(row["version"], data.expected_version)
        result: T = await session.run_sync(apply, current, row, now)
        if key is not None:
            await session.execute(
                insert(idempotency_keys).values(
                    operation=operation,
                    key=key,
                    principal_id=current.id,
                    fingerprint=fingerprint,
                    fingerprint_version=1,
                    result=result.model_dump(mode="json"),
                    expires_at=now
                    + timedelta(hours=request.app.state.settings.command_replay_hours),
                )
            )
        await session.execute(
            insert(audit_logs).values(
                action=operation,
                actor_id=current.id,
                resource_type=resource,
                resource_id=resource_id,
                correlation_id=request.state.request_id,
            )
        )
        return result


def _one(session: Session, query: Any) -> Any:
    record = session.execute(query).mappings().one_or_none()
    if record is None:
        raise missing()
    return record


def ticket_action_allowed(
    current: Principal, row: Any, action: str, *, primary_scope: bool
) -> bool:
    if not current.roles.isdisjoint(MANAGERS):
        return True
    return primary_scope and (
        ("department_manager" in current.roles and action != "update")
        or (
            action == "transition"
            and "department_employee" in current.roles
            and row["assignee_id"] == current.id
        )
    )


def _ticket_row(session: Session, current: Principal, identifier: UUID, action: str) -> Any:
    scoped = ticket_query(current).where(tickets.c.id == identifier)
    row = _one(session, scoped)
    session.execute(select(calls.c.id).where(calls.c.id == row["call_id"]).with_for_update())
    row = _one(session, scoped.with_for_update(of=tickets))
    if not current.roles.isdisjoint(MANAGERS):
        return row
    primary = bool(session.scalar(select(department_scope(row["issue_id"], current, primary=True))))
    if not ticket_action_allowed(current, row, action, primary_scope=primary):
        raise forbidden()
    return row


def _primary(session: Session, issue: UUID) -> UUID:
    row = _one(
        session,
        select(department_assignments.c.department_id)
        .join(departments, departments.c.id == department_assignments.c.department_id)
        .where(
            department_assignments.c.issue_id == issue,
            department_assignments.c.role == "PRIMARY",
            department_assignments.c.ended_at.is_(None),
            departments.c.active.is_(True),
        )
        .with_for_update(of=departments),
    )
    return cast(UUID, row["department_id"])


def assignee_candidates(department: UUID) -> Select[Any]:
    return (
        select(users.c.id, users.c.display_name)
        .join(user_departments, user_departments.c.user_id == users.c.id)
        .where(
            users.c.active.is_(True),
            user_departments.c.department_id == department,
            exists(
                select(user_roles.c.user_id).where(
                    user_roles.c.user_id == users.c.id,
                    user_roles.c.role_code.in_(("department_manager", "department_employee")),
                )
            ),
        )
    )


def _eligible_assignee(session: Session, identifier: UUID, department: UUID) -> bool:
    return (
        session.scalar(assignee_candidates(department).where(users.c.id == identifier)) is not None
    )


def _edit_ticket(
    session: Session,
    current: Principal,
    row: Any,
    now: datetime,
    action: str,
    data: TicketPatch | Transition | Assignment,
) -> Ticket:
    identifier = row["id"]
    initial_state = row["state"]
    changes: dict[str, Any] = {}
    details: dict[str, Any] = {}
    if isinstance(data, Transition):
        if data.state not in Sequence.get(initial_state, set()):
            raise invalid_state()
        if data.state == "REJECTED" and current.roles.isdisjoint(MANAGERS):
            raise forbidden()
        changes["state"] = data.state
    elif isinstance(data, Assignment):
        if initial_state in ("CLOSED", "REJECTED"):
            raise invalid_state()
        if data.assignee_id is not None and not _eligible_assignee(
            session, data.assignee_id, _primary(session, row["issue_id"])
        ):
            raise ApiError(
                409, "ineligible_assignee", "Assignee is unavailable for this department."
            )
        changes["assignee_id"] = data.assignee_id
        if initial_state == "OPEN" and data.assignee_id is not None:
            changes["state"] = "ASSIGNED"
        elif initial_state == "ASSIGNED" and data.assignee_id is None:
            changes["state"] = "OPEN"
        details["assignee_id"] = str(data.assignee_id) if data.assignee_id else None
    else:
        if initial_state in ("CLOSED", "REJECTED"):
            raise invalid_state()
        if data.priority is not None:
            changes["priority"] = data.priority
            details["priority"] = data.priority
        if data.primary is not None or data.supporting is not None:
            _reassign_departments(session, current, row, now, data, changes, details)
        if not changes and not details:
            raise ApiError(422, "invalid_input", "Choose at least one ticket change.")
    result = (
        session.execute(
            update(tickets)
            .where(tickets.c.id == identifier)
            .values(**changes, updated_at=now, version=row["version"] + 1)
            .returning(tickets),
        )
        .mappings()
        .one()
    )
    session.execute(
        insert(ticket_status_history).values(
            ticket_id=identifier,
            actor_id=current.id,
            action=action.upper(),
            previous_state=initial_state,
            state=result["state"],
            reason=data.reason,
            details=details,
        )
    )
    return Ticket.model_validate(dict(result, call_id=row["call_id"]))


def _reassign_departments(
    session: Session,
    current: Principal,
    row: Any,
    now: datetime,
    data: TicketPatch,
    changes: dict[str, Any],
    details: dict[str, Any],
) -> None:
    issue = row["issue_id"]
    assignments = session.execute(
        select(department_assignments, departments.c.code)
        .join(departments, departments.c.id == department_assignments.c.department_id)
        .where(
            department_assignments.c.issue_id == issue, department_assignments.c.ended_at.is_(None)
        )
        .order_by(department_assignments.c.department_id)
    ).all()
    primary = next(record for record in assignments if record.role == "PRIMARY")
    primary_code = data.primary or primary.code
    supporting = (
        data.supporting
        if data.supporting is not None
        else tuple(record.code for record in assignments if record.role == "SUPPORTING")
    )
    route = {primary_code: "PRIMARY", **{code: "SUPPORTING" for code in supporting}}
    if len(route) != len(supporting) + 1:
        raise ApiError(422, "invalid_input", "Department assignments must be distinct.")
    available = {
        record.code: record.id
        for record in session.execute(
            select(departments.c.id, departments.c.code, departments.c.active)
            .where(departments.c.code.in_(route))
            .order_by(departments.c.id)
            .with_for_update()
        )
        if record.active
    }
    if available.keys() != route.keys():
        raise ApiError(409, "inactive_department", "A requested department is unavailable.")
    previous = {record.code: record.role for record in assignments}
    session.execute(
        update(department_assignments)
        .where(
            department_assignments.c.id.in_(
                [record.id for record in assignments if route.get(record.code) != record.role]
            ),
        )
        .values(ended_at=now)
    )
    for code, role in route.items():
        if previous.get(code) != role:
            session.execute(
                insert(department_assignments).values(
                    issue_id=issue,
                    department_id=available[code],
                    complaint_id=primary.complaint_id,
                    role=role,
                    provenance={"actor_id": str(current.id), "action": "ticket.update"},
                )
            )
    if (
        primary_code != primary.code
        and row["assignee_id"] is not None
        and not _eligible_assignee(session, row["assignee_id"], available[primary_code])
    ):
        changes["assignee_id"] = None
        if row["state"] == "ASSIGNED":
            changes["state"] = "OPEN"
    details["departments"] = route
    details["previous_departments"] = previous


async def _ticket_command(
    request: Request,
    principal: Principal,
    identifier: UUID,
    action: str,
    data: TicketPatch | Transition | Assignment,
    key: str | None,
) -> Ticket:
    return await command(
        request,
        principal,
        identifier,
        f"ticket.{action}",
        Ticket,
        data,
        key,
        lambda session, current: _ticket_row(session, current, identifier, action),
        lambda session, current, row, now: _edit_ticket(session, current, row, now, action, data),
    )


@router.patch("/tickets/{ticket_id}", responses=COMMAND_ERRORS)
async def edit_ticket(
    request: Request,
    principal: CurrentPrincipal,
    ticket_id: UUID,
    data: TicketPatch,
) -> Ticket:
    return await _ticket_command(request, principal, ticket_id, "update", data, None)


@router.post("/tickets/{ticket_id}/assign", responses=COMMAND_ERRORS)
async def assign_ticket(
    request: Request,
    principal: CurrentPrincipal,
    ticket_id: UUID,
    data: Assignment,
    idempotency_key: IdempotencyKey,
) -> Ticket:
    return await _ticket_command(request, principal, ticket_id, "assign", data, idempotency_key)


@router.post("/tickets/{ticket_id}/transition", responses=COMMAND_ERRORS)
async def transition_ticket(
    request: Request,
    principal: CurrentPrincipal,
    ticket_id: UUID,
    data: Transition,
    idempotency_key: IdempotencyKey,
) -> Ticket:
    return await _ticket_command(request, principal, ticket_id, "transition", data, idempotency_key)


def _reprocess_row(session: Session, current: Principal, call_id: UUID) -> Any:
    current.require(*MANAGERS)
    session.execute(select(capacity_slots.c.singleton).with_for_update())
    _one(
        session,
        select(calls.c.id)
        .where(calls.c.id == call_id, calls.c.registered_at.is_not(None))
        .with_for_update(),
    )
    return _one(
        session,
        select(processing_jobs, audio_files.c.availability)
        .join(audio_files, audio_files.c.id == processing_jobs.c.audio_id)
        .where(processing_jobs.c.call_id == call_id)
        .order_by(processing_jobs.c.run_number.desc())
        .limit(1)
        .with_for_update(of=processing_jobs),
    )


def _new_run(
    session: Session,
    row: Any,
    now: datetime,
    correlation: str,
    cap: int,
    mock: bool,
    gapgpt_customer_export: bool,
) -> ReprocessResult:
    if row["state"] in (*ACTIVE, "NEEDS_REVIEW"):
        raise ApiError(409, "active_run", "The call already has an active run.")
    if row["availability"] != "AVAILABLE":
        raise ApiError(409, "audio_unavailable", "The original recording is unavailable.")
    active = (
        select(func.count()).select_from(processing_jobs).where(processing_jobs.c.state.in_(ACTIVE))
    )
    reservations = (
        select(func.count())
        .select_from(upload_attempts)
        .where(
            upload_attempts.c.state == "RESERVED",
            upload_attempts.c.lease_expires_at > now,
        )
    )
    if (
        session.execute(
            select(active.scalar_subquery() + reservations.scalar_subquery())
        ).scalar_one()
        >= cap
    ):
        raise ApiError(503, "capacity_exhausted", "Registration capacity is exhausted.")
    policy = session.scalar(select(policy_activation.c.policy_id))
    if policy is None:
        raise ApiError(503, "policy_unavailable", "No active routing policy.")
    job = start_run(
        session,
        call_id=row["call_id"],
        audio_id=row["audio_id"],
        policy_id=policy,
        audio_sha256=row["audio_sha256"],
        correlation_id=correlation,
        now=now,
        run_number=row["run_number"] + 1,
        parent_job_id=row["id"],
        mock=mock,
        gapgpt_customer_export=gapgpt_customer_export,
    )
    return ReprocessResult(call_id=row["call_id"], job_id=job, parent_job_id=row["id"])


@router.post(
    "/calls/{call_id}/reprocess",
    status_code=202,
    responses={**COMMAND_ERRORS, 503: {"model": ErrorResponse}},
)
async def reprocess(
    request: Request,
    response: Response,
    principal: CurrentPrincipal,
    call_id: UUID,
    data: Versioned,
    idempotency_key: IdempotencyKey,
) -> ReprocessResult:
    result = await command(
        request,
        principal,
        call_id,
        "call.reprocess",
        ReprocessResult,
        data,
        idempotency_key,
        lambda session, current: _reprocess_row(session, current, call_id),
        lambda session, _, row, now: _new_run(
            session,
            row,
            now,
            request.state.request_id,
            request.app.state.settings.pending_work_cap,
            request.app.state.settings.mock_providers,
            request.app.state.settings.gapgpt_customer_export,
        ),
    )
    response.headers["Location"] = f"/api/v1/jobs/{result.job_id}"
    return result


def review_row(session: Session, current: Principal, review: UUID, *, assign: bool = False) -> Any:
    if assign:
        current.require(*MANAGERS)
    query = review_query(current).where(human_reviews.c.id == review)
    row = _one(session, query)
    call = session.scalar(
        select(processing_jobs.c.call_id).where(processing_jobs.c.id == row["job_id"])
    )
    session.execute(select(calls.c.id).where(calls.c.id == call).with_for_update())
    session.execute(
        select(processing_jobs.c.id).where(processing_jobs.c.id == row["job_id"]).with_for_update()
    )
    return _one(session, query.with_for_update(of=human_reviews))
