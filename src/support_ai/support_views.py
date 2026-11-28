"""PostgreSQL-scoped projections for calls, complaints, tickets and reviews."""

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Request
from sqlalchemy import Select, exists, false, insert, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from support_ai.auth import CurrentPrincipal, Principal
from support_ai.catalog import MANAGERS, Entity, Page, PageSize, _page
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


class Call(Entity):
    source_id: UUID
    customer_id: UUID | None
    recorded_at: datetime
    registered_at: datetime


class Complaint(Entity):
    call_id: UUID
    job_id: UUID
    issue_id: UUID | None
    resolution: str
    approved: bool
    summary: str | None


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


def _calls(principal: Principal) -> Select[Any]:
    query = select(calls).where(calls.c.registered_at.is_not(None))
    if principal.roles.isdisjoint((*MANAGERS, "auditor")):
        principal.require("integration_service")
        return query.where(calls.c.source_id.in_(principal.sources))
    return query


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
    cursor: str | None = None,
    limit: PageSize = 25,
) -> Page[Call]:
    query = _calls(principal)
    if source_id is not None:
        query = query.where(calls.c.source_id == source_id)
    if customer_id is not None:
        principal.require(*MANAGERS)
        query = query.where(calls.c.customer_id == customer_id)
    if state is not None:
        latest_state = (
            select(processing_jobs.c.state)
            .where(processing_jobs.c.call_id == calls.c.id)
            .order_by(processing_jobs.c.run_number.desc())
            .limit(1)
            .scalar_subquery()
        )
        query = query.where(latest_state == state.upper())
    if since is not None:
        query = query.where(calls.c.recorded_at >= since)
    if until is not None:
        query = query.where(calls.c.recorded_at <= until)
    async with request.app.state.database() as session:
        page = await _page(
            session,
            query,
            calls.c,
            Call,
            context=f"calls:{principal.id}:{source_id}:{customer_id}:{state}:{since}:{until}",
            cursor=cursor,
            limit=limit,
        )
        if principal.roles.isdisjoint(MANAGERS):
            page.items = [item.model_copy(update={"customer_id": None}) for item in page.items]
        return page


@router.get("/calls/{call_id}")
async def get_call(request: Request, principal: CurrentPrincipal, call_id: UUID) -> Call:
    async with request.app.state.database() as session:
        row = await one(session, _calls(principal).where(calls.c.id == call_id))
        values = dict(row)
        if principal.roles.isdisjoint(MANAGERS):
            values["customer_id"] = None
        return Call.model_validate(values)


@router.get("/calls/{call_id}/transcripts")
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
) -> Page[Complaint]:
    query = complaint_query(principal)
    if call_id is not None:
        query = query.where(complaints.c.call_id == call_id)
    if department_id is not None:
        if principal.roles.isdisjoint(MANAGERS) and department_id not in principal.departments:
            raise missing()
        query = query.where(
            exists(
                select(department_assignments.c.id).where(
                    department_assignments.c.issue_id == complaints.c.issue_id,
                    department_assignments.c.department_id == department_id,
                    department_assignments.c.ended_at.is_(None),
                )
            )
        )
    if resolution is not None:
        query = query.where(complaint_revisions.c.resolution == resolution)
    async with request.app.state.database() as session:
        return await _page(
            session,
            query,
            complaints.c,
            Complaint,
            context=f"complaints:{principal.id}:{call_id}:{department_id}:{resolution}",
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
    cursor: str | None = None,
    limit: PageSize = 25,
) -> Page[Complaint]:
    return await _complaints(request, principal, call_id, department_id, resolution, cursor, limit)


@router.get("/calls/{call_id}/complaints")
async def call_complaints(
    request: Request,
    principal: CurrentPrincipal,
    call_id: UUID,
    cursor: str | None = None,
    limit: PageSize = 25,
) -> Page[Complaint]:
    return await _complaints(request, principal, call_id, None, None, cursor, limit)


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
    cursor: str | None = None,
    limit: PageSize = 25,
) -> Page[Ticket]:
    query = ticket_query(principal)
    if call_id is not None:
        query = query.where(issues.c.call_id == call_id)
    if state is not None:
        query = query.where(tickets.c.state == state.upper())
    async with request.app.state.database() as session:
        return await _page(
            session,
            query,
            tickets.c,
            Ticket,
            context=f"tickets:{principal.id}:{call_id}:{state}",
            cursor=cursor,
            limit=limit,
        )


@router.get("/tickets/{ticket_id}")
async def get_ticket(request: Request, principal: CurrentPrincipal, ticket_id: UUID) -> Ticket:
    async with request.app.state.database() as session:
        return Ticket.model_validate(
            await one(session, ticket_query(principal).where(tickets.c.id == ticket_id))
        )


@router.get("/tickets/{ticket_id}/history")
async def get_ticket_history(
    request: Request,
    principal: CurrentPrincipal,
    ticket_id: UUID,
) -> list[dict[str, Any]]:
    async with request.app.state.database() as session:
        await one(session, ticket_query(principal).where(tickets.c.id == ticket_id))
        fields = ticket_status_history.c
        columns: tuple[Any, ...] = (
            fields.id,
            fields.action,
            fields.previous_state,
            fields.state,
            fields.created_at,
        )
        if not principal.roles.isdisjoint(MANAGERS):
            columns += (fields.actor_id, fields.reason, fields.details)
        rows = (
            await session.execute(
                select(*columns)
                .where(fields.ticket_id == ticket_id)
                .order_by(fields.created_at, fields.id)
            )
        ).mappings()
        return [dict(row) for row in rows]


@router.get("/reviews")
async def list_reviews(
    request: Request,
    principal: CurrentPrincipal,
    job_id: UUID | None = None,
    state: str | None = None,
    cursor: str | None = None,
    limit: PageSize = 25,
) -> Page[Review]:
    query = review_query(principal)
    if job_id is not None:
        query = query.where(human_reviews.c.job_id == job_id)
    if state is not None:
        query = query.where(human_reviews.c.state == state.upper())
    async with request.app.state.database() as session:
        return await _page(
            session,
            query,
            human_reviews.c,
            Review,
            context=f"reviews:{principal.id}:{job_id}:{state}",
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
