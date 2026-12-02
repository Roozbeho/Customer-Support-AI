"""PostgreSQL-scoped projections for calls, complaints, tickets and reviews."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import AwareDatetime, BaseModel, SerializerFunctionWrapHandler, model_serializer
from sqlalchemy import Select, exists, false, func, insert, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from support_ai.auth import CurrentPrincipal, Principal
from support_ai.catalog import (
    MANAGERS,
    PAGE_ERRORS,
    Entity,
    Page,
    PageCursor,
    PageSize,
    _page,
    extended_cursor_context,
    history_context,
    history_snapshot,
)
from support_ai.errors import ApiError
from support_ai.persistence.schema_v1 import (
    audit_logs,
    calls,
    complaint_evidence,
    complaint_revisions,
    complaints,
    department_assignments,
    departments,
    human_reviews,
    issues,
    model_predictions,
    processing_jobs,
    review_actions,
    ticket_status_history,
    tickets,
    transcript_segments,
    transcripts,
)

router = APIRouter(prefix="/api/v1", tags=["support records"])
DEPARTMENT_ROLES = ("department_manager", "department_employee")


class JobBrief(BaseModel):
    id: UUID
    state: str
    run_number: int
    version: int


class Call(Entity):
    source_id: UUID
    customer_id: UUID | None
    recorded_at: datetime
    registered_at: datetime
    latest_job: JobBrief | None = None


class Complaint(Entity):
    call_id: UUID
    job_id: UUID
    issue_id: UUID | None
    transcript_id: UUID
    extraction_id: UUID
    resolution: str
    approved: bool
    summary: str | None
    title: str


class Ticket(Entity):
    issue_id: UUID
    call_id: UUID
    number: int
    priority: int
    assignee_id: UUID | None
    state: str
    updated_at: datetime
    version: int


class Review(Entity):
    job_id: UUID
    complaint_id: UUID | None
    reviewer_id: UUID | None
    state: str
    reason_code: str
    version: int


def missing() -> ApiError:
    return ApiError(404, "not_found", "Resource not found.")


def department_scope(issue: Any, principal: Principal, *, primary: bool = False) -> Any:
    query = (
        select(department_assignments.c.id)
        .join(departments, departments.c.id == department_assignments.c.department_id)
        .where(
            department_assignments.c.issue_id == issue,
            department_assignments.c.ended_at.is_(None),
            departments.c.active.is_(True),
            department_assignments.c.department_id.in_(principal.departments),
        )
    )
    if primary:
        query = query.where(department_assignments.c.role == "PRIMARY")
    return exists(query)


async def check_department_filter(
    session: AsyncSession, principal: Principal, department_id: UUID
) -> None:
    if principal.roles.isdisjoint(MANAGERS) and department_id not in principal.departments:
        raise missing()
    await one(
        session,
        select(departments.c.id).where(
            departments.c.id == department_id, departments.c.active.is_(True)
        ),
    )


def issue_in_department(
    issue: Any, department_id: UUID, role: Literal["primary", "supporting", "any"] = "any"
) -> Any:
    matching = select(department_assignments.c.id).where(
        department_assignments.c.issue_id == issue,
        department_assignments.c.department_id == department_id,
        department_assignments.c.ended_at.is_(None),
    )
    if role != "any":
        matching = matching.where(department_assignments.c.role == role.upper())
    return exists(matching)


def call_in_department(department_id: UUID) -> Any:
    return exists(
        select(issues.c.id).where(
            issues.c.call_id == calls.c.id, issue_in_department(issues.c.id, department_id)
        )
    )


def review_in_department(department_id: UUID) -> Any:
    return exists(
        select(complaints.c.id).where(
            complaints.c.id == human_reviews.c.complaint_id,
            issue_in_department(complaints.c.issue_id, department_id),
        )
    )


def _calls(principal: Principal) -> Select[Any]:
    query = select(calls).where(calls.c.registered_at.is_not(None))
    if principal.roles.isdisjoint((*MANAGERS, "auditor")):
        principal.require("integration_service")
        return query.where(calls.c.source_id.in_(principal.sources))
    return query


def latest_job_column(column: Any, call_id: Any) -> Any:
    return (
        select(column)
        .where(processing_jobs.c.call_id == call_id)
        .order_by(processing_jobs.c.run_number.desc())
        .limit(1)
        .scalar_subquery()
    )


def _created_between(
    query: Select[Any], column: Any, since: datetime | None, before: datetime | None
) -> Select[Any]:
    if since is not None:
        query = query.where(column >= since)
    if before is not None:
        query = query.where(column < before)
    return query


def _call_job_projection(query: Select[Any]) -> Select[Any]:
    latest = (
        select(*(processing_jobs.c[key] for key in ("id", "state", "run_number", "version")))
        .where(processing_jobs.c.call_id == calls.c.id)
        .order_by(processing_jobs.c.run_number.desc())
        .limit(1)
        .lateral()
    )
    return query.outerjoin(latest, true()).add_columns(
        func.to_jsonb(latest.table_valued()).label("latest_job")
    )


def complaint_query(principal: Principal) -> Select[Any]:
    latest = (
        select(complaint_revisions.c.id)
        .where(complaint_revisions.c.complaint_id == complaints.c.id)
        .order_by(complaint_revisions.c.revision.desc())
        .limit(1)
        .correlate(complaints)
        .scalar_subquery()
    )
    query = select(
        complaints,
        complaint_revisions.c.id.label("revision_id"),
        complaint_revisions.c.resolution,
        complaint_revisions.c.approved,
        complaint_revisions.c.summary,
        complaint_revisions.c.title,
    ).join(complaint_revisions, complaint_revisions.c.id == latest)
    if not principal.roles.isdisjoint(MANAGERS):
        return query
    scopes = []
    if not principal.roles.isdisjoint(DEPARTMENT_ROLES):
        scopes.append(
            complaint_revisions.c.approved.is_(True)
            & department_scope(complaints.c.issue_id, principal)
        )
    if "ai_reviewer" in principal.roles:
        scopes.append(
            exists(
                select(human_reviews.c.id).where(
                    human_reviews.c.complaint_id == complaints.c.id,
                    human_reviews.c.reviewer_id == principal.id,
                    human_reviews.c.state == "OPEN",
                )
            )
        )
    return query.where(or_(false(), *scopes))


def ticket_query(principal: Principal) -> Select[Any]:
    query = select(tickets, issues.c.call_id).join(issues, issues.c.id == tickets.c.issue_id)
    if principal.roles.isdisjoint(MANAGERS):
        principal.require(*DEPARTMENT_ROLES)
        query = query.where(department_scope(tickets.c.issue_id, principal))
    return query


def review_query(principal: Principal) -> Select[Any]:
    query = select(human_reviews)
    if principal.roles.isdisjoint(MANAGERS):
        principal.require("ai_reviewer")
        query = query.where(
            human_reviews.c.reviewer_id == principal.id, human_reviews.c.state == "OPEN"
        )
    return query


async def one(session: AsyncSession, query: Select[Any]) -> Any:
    row = (await session.execute(query)).mappings().one_or_none()
    if row is None:
        raise missing()
    return row


@router.get("/calls")
async def list_calls(
    request: Request,
    principal: CurrentPrincipal,
    source_id: UUID | None = None,
    customer_id: UUID | None = None,
    state: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    before: AwareDatetime | None = None,
    call_id: UUID | None = None,
    department_id: UUID | None = None,
    sort: Literal["oldest", "newest"] | None = None,
    cursor: str | None = None,
    limit: PageSize = 25,
) -> Page[Call]:
    query = _calls(principal)
    if not principal.roles.isdisjoint(MANAGERS):
        query = _call_job_projection(query)
    if call_id is not None:
        query = query.where(calls.c.id == call_id)
    if department_id is not None:
        principal.require(*MANAGERS)
        query = query.where(call_in_department(department_id))
    if source_id is not None:
        query = query.where(calls.c.source_id == source_id)
    if customer_id is not None:
        principal.require(*MANAGERS)
        query = query.where(calls.c.customer_id == customer_id)
    if state is not None:
        latest_state = latest_job_column(processing_jobs.c.state, calls.c.id)
        query = query.where(latest_state == state.upper())
    if since is not None:
        query = query.where(calls.c.recorded_at >= since)
    if until is not None:
        query = query.where(calls.c.recorded_at <= until)
    if before is not None:
        query = query.where(calls.c.recorded_at < before)
    context = f"calls:{principal.id}:{source_id}:{customer_id}:{state}:{since}:{until}"
    if call_id is not None or department_id is not None or before is not None or sort is not None:
        context = extended_cursor_context(
            f"calls:{principal.id}",
            source_id,
            customer_id,
            state.upper() if state else None,
            since,
            until,
            call_id,
            department_id,
            before,
            sort or "newest",
        )
    async with request.app.state.database() as session:
        if department_id is not None:
            await check_department_filter(session, principal, department_id)
        page = await _page(
            session,
            query,
            calls.c,
            Call,
            context=context,
            cursor=cursor,
            limit=limit,
            oldest_first=sort == "oldest",
        )
        if principal.roles.isdisjoint(MANAGERS):
            page.items = [item.model_copy(update={"customer_id": None}) for item in page.items]
        return page


@router.get("/calls/{call_id}")
async def get_call(request: Request, principal: CurrentPrincipal, call_id: UUID) -> Call:
    async with request.app.state.database() as session:
        query = _calls(principal).where(calls.c.id == call_id)
        if not principal.roles.isdisjoint(MANAGERS):
            query = _call_job_projection(query)
        row = await one(session, query)
        values = dict(row)
        if principal.roles.isdisjoint(MANAGERS):
            values["customer_id"] = None
        return Call.model_validate(values)


async def get_transcripts(
    request: Request,
    principal: CurrentPrincipal,
    call_id: UUID,
) -> list[dict[str, Any]]:
    if not principal.full_recordings:
        raise missing()
    async with request.app.state.database.begin() as session:
        await one(session, _calls(principal).where(calls.c.id == call_id))
        rows = (
            await session.execute(
                select(transcripts)
                .join(processing_jobs, processing_jobs.c.id == transcripts.c.job_id)
                .where(processing_jobs.c.call_id == call_id)
                .order_by(processing_jobs.c.run_number)
            )
        ).mappings()
        await session.execute(
            insert(audit_logs).values(
                actor_id=principal.id,
                action="transcript.read",
                resource_type="call",
                resource_id=call_id,
                correlation_id=request.state.request_id,
            )
        )
        originals = [dict(row, segments=[]) for row in rows]
        by_id = {row["id"]: row for row in originals}
        segments = (
            await session.execute(
                select(transcript_segments)
                .where(transcript_segments.c.transcript_id.in_(by_id))
                .order_by(transcript_segments.c.ordinal)
            )
        ).mappings()
        for segment in segments:
            by_id[segment["transcript_id"]]["segments"].append(dict(segment))
        return originals


async def _complaints(
    request: Request,
    principal: Principal,
    call_id: UUID | None,
    department_id: UUID | None,
    resolution: str | None,
    cursor: str | None,
    limit: int,
    *,
    job_id: UUID | None = None,
    latest_run: bool = False,
    created_since: AwareDatetime | None = None,
    created_before: AwareDatetime | None = None,
) -> Page[Complaint]:
    query = complaint_query(principal)
    if call_id is not None:
        query = query.where(complaints.c.call_id == call_id)
    if department_id is not None:
        query = query.where(issue_in_department(complaints.c.issue_id, department_id))
    if resolution is not None:
        query = query.where(complaint_revisions.c.resolution == resolution)
    if job_id is not None:
        query = query.where(complaints.c.job_id == job_id)
    if latest_run:
        query = query.where(
            complaints.c.job_id == latest_job_column(processing_jobs.c.id, complaints.c.call_id)
        )
    query = _created_between(query, complaints.c.created_at, created_since, created_before)
    context = f"complaints:{principal.id}:{call_id}:{department_id}:{resolution}"
    if job_id is not None or latest_run or created_since or created_before:
        context = extended_cursor_context(
            context, job_id, latest_run, created_since, created_before
        )
    async with request.app.state.database() as session:
        if department_id is not None:
            await check_department_filter(session, principal, department_id)
        return await _page(
            session,
            query,
            complaints.c,
            Complaint,
            context=context,
            cursor=cursor,
            limit=limit,
        )


@router.get("/complaints")
async def list_complaints(
    request: Request,
    principal: CurrentPrincipal,
    call_id: UUID | None = None,
    department_id: UUID | None = None,
    resolution: str | None = None,
    job_id: UUID | None = None,
    latest_run: bool = False,
    created_since: AwareDatetime | None = None,
    created_before: AwareDatetime | None = None,
    cursor: str | None = None,
    limit: PageSize = 25,
) -> Page[Complaint]:
    return await _complaints(
        request,
        principal,
        call_id,
        department_id,
        resolution,
        cursor,
        limit,
        job_id=job_id,
        latest_run=latest_run,
        created_since=created_since,
        created_before=created_before,
    )


@router.get("/calls/{call_id}/complaints")
async def call_complaints(
    request: Request,
    principal: CurrentPrincipal,
    call_id: UUID,
    job_id: UUID | None = None,
    cursor: str | None = None,
    limit: PageSize = 25,
) -> Page[Complaint]:
    return await _complaints(request, principal, call_id, None, None, cursor, limit, job_id=job_id)


@router.get("/complaints/{complaint_id}")
async def get_complaint(
    request: Request,
    principal: CurrentPrincipal,
    complaint_id: UUID,
) -> Complaint:
    async with request.app.state.database() as session:
        row = await one(session, complaint_query(principal).where(complaints.c.id == complaint_id))
        return Complaint.model_validate(row)


@router.get("/complaints/{complaint_id}/evidence")
async def get_evidence(
    request: Request,
    principal: CurrentPrincipal,
    complaint_id: UUID,
) -> list[dict[str, Any]]:
    async with request.app.state.database() as session:
        row = await one(session, complaint_query(principal).where(complaints.c.id == complaint_id))
        evidence = (
            await session.execute(
                select(
                    complaint_evidence.c.segment_id,
                    complaint_evidence.c.start_offset,
                    complaint_evidence.c.end_offset,
                    transcript_segments.c.original_text,
                    transcript_segments.c.start_ms,
                    transcript_segments.c.end_ms,
                )
                .join(
                    transcript_segments, transcript_segments.c.id == complaint_evidence.c.segment_id
                )
                .where(complaint_evidence.c.revision_id == row["revision_id"])
                .order_by(transcript_segments.c.ordinal, complaint_evidence.c.start_offset)
            )
        ).mappings()
        return [
            {
                **{key: value for key, value in item.items() if key != "original_text"},
                "text": item["original_text"][item["start_offset"] : item["end_offset"]],
            }
            for item in evidence
        ]


@router.get("/complaints/{complaint_id}/predictions")
async def get_predictions(
    request: Request,
    principal: CurrentPrincipal,
    complaint_id: UUID,
) -> list[dict[str, Any]]:
    if principal.roles.isdisjoint((*MANAGERS, "ml_engineer")):
        raise missing()
    async with request.app.state.database() as session:
        row = await one(session, select(complaints.c.job_id).where(complaints.c.id == complaint_id))
        query = (
            select(model_predictions)
            .join(transcripts, transcripts.c.id == model_predictions.c.transcript_id)
            .where(model_predictions.c.job_id == row["job_id"])
        )
        if principal.roles.isdisjoint(MANAGERS):
            query = query.where(transcripts.c.synthetic.is_(True))
        return [dict(item) for item in (await session.execute(query)).mappings()]


@router.get("/tickets")
async def list_tickets(
    request: Request,
    principal: CurrentPrincipal,
    call_id: UUID | None = None,
    state: str | None = None,
    number: int | None = None,
    issue_id: UUID | None = None,
    department_id: UUID | None = None,
    department_role: Literal["primary", "supporting", "any"] = "any",
    priority: int | None = None,
    created_since: AwareDatetime | None = None,
    created_before: AwareDatetime | None = None,
    assignment: Literal["all", "mine", "unassigned"] = "all",
    cursor: str | None = None,
    limit: PageSize = 25,
) -> Page[Ticket]:
    query = ticket_query(principal)
    if call_id is not None:
        query = query.where(issues.c.call_id == call_id)
    if state is not None:
        query = query.where(tickets.c.state == state.upper())
    if number is not None:
        query = query.where(tickets.c.number == number)
    if issue_id is not None:
        query = query.where(tickets.c.issue_id == issue_id)
    if department_id is not None:
        query = query.where(issue_in_department(tickets.c.issue_id, department_id, department_role))
    elif department_role != "any":
        raise ApiError(422, "invalid_input", "Department role requires a department.")
    if priority is not None:
        query = query.where(tickets.c.priority == priority)
    if assignment == "mine":
        query = query.where(tickets.c.assignee_id == principal.id)
    elif assignment == "unassigned":
        query = query.where(tickets.c.assignee_id.is_(None))
    query = _created_between(query, tickets.c.created_at, created_since, created_before)
    context = f"tickets:{principal.id}:{call_id}:{state}"
    if (
        any(
            value is not None
            for value in (number, issue_id, department_id, priority, created_since, created_before)
        )
        or assignment != "all"
    ):
        context = extended_cursor_context(
            context,
            number,
            issue_id,
            department_id,
            department_role,
            priority,
            created_since,
            created_before,
            assignment,
        )
    async with request.app.state.database() as session:
        if department_id is not None:
            await check_department_filter(session, principal, department_id)
        return await _page(
            session,
            query,
            tickets.c,
            Ticket,
            context=context,
            cursor=cursor,
            limit=limit,
        )


@router.get("/tickets/{ticket_id}")
async def get_ticket(request: Request, principal: CurrentPrincipal, ticket_id: UUID) -> Ticket:
    async with request.app.state.database() as session:
        return Ticket.model_validate(
            await one(session, ticket_query(principal).where(tickets.c.id == ticket_id))
        )


class TicketHistoryItem(Entity):
    action: str
    previous_state: str | None
    state: str
    actor_id: UUID | None = None
    reason: str | None = None
    details: dict[str, Any] | None = None

    @model_serializer(mode="wrap")
    def redact_fields(self, handler: SerializerFunctionWrapHandler):  # type: ignore[no-untyped-def]
        # Omit the return annotation so Pydantic derives the response schema from the model.
        result = handler(self)
        for field in ("actor_id", "reason", "details"):
            if field not in self.model_fields_set:
                result.pop(field, None)
        return result


def ticket_history_query(ticket_id: UUID, manager: bool) -> Select[Any]:
    fields = ticket_status_history.c
    columns: tuple[Any, ...] = (
        fields.id,
        fields.action,
        fields.previous_state,
        fields.state,
        fields.created_at,
    )
    if manager:
        columns += (fields.actor_id, fields.reason, fields.details)
    return select(*columns).where(fields.ticket_id == ticket_id)


@router.get("/tickets/{ticket_id}/history")
async def get_ticket_history(
    request: Request,
    principal: CurrentPrincipal,
    ticket_id: UUID,
) -> list[dict[str, Any]]:
    async with request.app.state.database() as session:
        await one(session, ticket_query(principal).where(tickets.c.id == ticket_id))
        fields = ticket_status_history.c
        query = ticket_history_query(ticket_id, principal.full_recordings)
        rows = (await session.execute(query.order_by(fields.created_at, fields.id))).mappings()
        return [dict(row) for row in rows]


@router.get("/tickets/{ticket_id}/history/page", responses=PAGE_ERRORS)
async def page_ticket_history(
    request: Request,
    principal: CurrentPrincipal,
    ticket_id: UUID,
    cursor: PageCursor | None = None,
    limit: PageSize = 25,
) -> Page[TicketHistoryItem]:
    async with history_snapshot(request, principal) as (session, current):
        await one(session, ticket_query(current).where(tickets.c.id == ticket_id))
        return await _page(
            session,
            ticket_history_query(ticket_id, current.full_recordings),
            ticket_status_history.c,
            TicketHistoryItem,
            context=history_context("ticket-history", current, ticket_id),
            cursor=cursor,
            limit=limit,
            oldest_first=True,
        )


@router.get("/reviews")
async def list_reviews(
    request: Request,
    principal: CurrentPrincipal,
    job_id: UUID | None = None,
    state: str | None = None,
    reason_code: str | None = None,
    department_id: UUID | None = None,
    created_since: AwareDatetime | None = None,
    created_before: AwareDatetime | None = None,
    cursor: str | None = None,
    limit: PageSize = 25,
) -> Page[Review]:
    query = review_query(principal)
    if job_id is not None:
        query = query.where(human_reviews.c.job_id == job_id)
    if state is not None:
        query = query.where(human_reviews.c.state == state.upper())
    if reason_code is not None:
        query = query.where(human_reviews.c.reason_code == reason_code)
    if department_id is not None:
        principal.require(*MANAGERS)
        query = query.where(review_in_department(department_id))
    query = _created_between(query, human_reviews.c.created_at, created_since, created_before)
    context = f"reviews:{principal.id}:{job_id}:{state}"
    if reason_code is not None or department_id is not None or created_since or created_before:
        context = extended_cursor_context(
            f"reviews:{principal.id}",
            job_id,
            state.upper() if state else None,
            reason_code,
            department_id,
            created_since,
            created_before,
        )
    async with request.app.state.database() as session:
        if department_id is not None:
            await check_department_filter(session, principal, department_id)
        return await _page(
            session,
            query,
            human_reviews.c,
            Review,
            context=context,
            cursor=cursor,
            limit=limit,
        )


@router.get("/reviews/{review_id}")
async def get_review(
    request: Request, principal: CurrentPrincipal, review_id: UUID
) -> dict[str, Any]:
    async with request.app.state.database() as session:
        row = await one(session, review_query(principal).where(human_reviews.c.id == review_id))
        result = Review.model_validate(row).model_dump(mode="json")
        proposal = row["proposal"]
        result["route"] = {
            key: proposal[key]
            for key in ("primary", "supporting", "score", "valid_evidence")
            if key in proposal
        }
        if not principal.roles.isdisjoint(MANAGERS):
            rows = (
                await session.execute(
                    select(review_actions)
                    .where(review_actions.c.review_id == review_id)
                    .order_by(review_actions.c.created_at, review_actions.c.id)
                )
            ).mappings()
            result["actions"] = [dict(action) for action in rows]
        return result
