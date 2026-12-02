"""Review assignment and evidence-preserving dispositions."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID, uuid4, uuid5

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import Select, exists, func, insert, select, update
from sqlalchemy.orm import Session

from support_ai.auth import CurrentPrincipal, Principal
from support_ai.catalog import (
    MANAGERS,
    PAGE_ERRORS,
    Code,
    Entity,
    Page,
    PageCursor,
    PageSize,
    _page,
    decode_ordinal,
    history_context,
    history_snapshot,
    ordinal_cursor,
)
from support_ai.errors import COMMAND_ERRORS, ApiError
from support_ai.identity import IdempotencyKey
from support_ai.persistence.schema_v1 import (
    complaint_revisions,
    complaints,
    department_assignments,
    departments,
    human_reviews,
    idempotency_keys,
    issues,
    processing_jobs,
    review_actions,
    routing_policies,
    tickets,
    transcript_segments,
    transcripts,
    user_roles,
    users,
)
from support_ai.providers import Candidate, Evidence, ShortText
from support_ai.run_views import Excerpt
from support_ai.support_commands import (
    ReviewerAssignment,
    Versioned,
    command,
    invalid_state,
    review_row,
)
from support_ai.support_views import Review, missing, one, review_query
from support_ai.ticket_effects import (
    Proposal,
    open_ticket,
    require_active_route,
    source_evidence,
    write_revision,
)

router = APIRouter(prefix="/api/v1/reviews", tags=["review commands"])


class Disposition(Versioned):
    disposition: Literal["new", "link", "distinct", "no_ticket"] = "new"
    issue_id: UUID | None = None

    @model_validator(mode="after")
    def link_identity(self) -> "Disposition":
        if (self.disposition == "link") != (self.issue_id is not None):
            raise ValueError("A link must identify exactly one existing issue.")
        return self


class Correction(Disposition):
    title: ShortText
    requested_action: ShortText | None = None
    resolved: bool = False
    evidence: tuple[Evidence, ...] = Field(min_length=1, max_length=20)
    primary: Code | None = None
    supporting: tuple[Code, ...] = Field(default=(), max_length=9)
    priority: int = Field(default=2, ge=1, le=5)

    @model_validator(mode="after")
    def route_fields(self) -> "Correction":
        creates_ticket = self.disposition in ("new", "distinct")
        if creates_ticket != (self.primary is not None) or (self.supporting and not creates_ticket):
            raise ValueError("A new ticket requires a primary department.")
        if len(set(self.supporting)) != len(self.supporting) or self.primary in self.supporting:
            raise ValueError("Departments must be distinct.")
        return self


def _save(
    session: Session,
    current: Principal,
    row: Any,
    action: str,
    data: Versioned,
    changes: dict[str, Any],
    details: dict[str, Any],
) -> Review:
    result = (
        session.execute(
            update(human_reviews)
            .where(human_reviews.c.id == row["id"])
            .values(**changes, version=row["version"] + 1)
            .returning(human_reviews)
        )
        .mappings()
        .one()
    )
    session.execute(
        insert(review_actions).values(
            actor_id=current.id,
            review_id=row["id"],
            action=action,
            reason=data.reason,
            details=details,
        )
    )
    return Review.model_validate(result)


def reviewer_candidates() -> Select[Any]:
    return (
        select(users.c.id, users.c.display_name)
        .join(user_roles, user_roles.c.user_id == users.c.id)
        .where(users.c.active.is_(True), user_roles.c.role_code == "ai_reviewer")
    )


def _assign(session: Session, current: Principal, row: Any, data: ReviewerAssignment) -> Review:
    if row["state"] != "OPEN":
        raise invalid_state()
    if (
        data.reviewer_id is not None
        and session.scalar(
            reviewer_candidates().where(users.c.id == data.reviewer_id).with_for_update(of=users)
        )
        is None
    ):
        raise ApiError(409, "ineligible_reviewer", "Reviewer is unavailable.")
    return _save(
        session,
        current,
        row,
        "ASSIGNED",
        data,
        {"reviewer_id": data.reviewer_id},
        {"reviewer_id": str(data.reviewer_id) if data.reviewer_id is not None else None},
    )


def assignable_evidence(row: Any) -> tuple[Evidence, ...]:
    proposal = row["proposal"]
    if not proposal.get("valid_evidence") or "candidate" not in proposal:
        return ()
    return Proposal.model_validate(proposal).candidate.evidence


def evidence_within(requested: tuple[Evidence, ...], permitted: tuple[Evidence, ...]) -> bool:
    return all(
        any(
            item.segment_id == source.segment_id
            and source.start <= item.start
            and item.end <= source.end
            for source in permitted
        )
        for item in requested
    )


def _issue(
    session: Session,
    current: Principal,
    row: Any,
    run: Any,
    data: Disposition,
) -> UUID | None:
    if data.disposition == "no_ticket":
        return None
    if data.disposition == "link":
        existing: UUID | None = session.scalar(
            select(issues.c.id)
            .join(tickets, tickets.c.issue_id == issues.c.id)
            .join(department_assignments, department_assignments.c.issue_id == issues.c.id)
            .join(departments, departments.c.id == department_assignments.c.department_id)
            .where(
                issues.c.id == data.issue_id,
                issues.c.call_id == run.call_id,
                department_assignments.c.ended_at.is_(None),
                department_assignments.c.role == "PRIMARY",
                departments.c.active.is_(True),
            )
            .with_for_update(of=departments)
        )
        if existing is None:
            raise ApiError(409, "invalid_issue", "The issue is unavailable for this call.")
        return existing
    if data.disposition == "distinct":
        current.require(*MANAGERS)
    elif run.run_number > 1 or session.scalar(
        select(exists(select(issues.c.id).where(issues.c.call_id == run.call_id)))
    ):
        raise ApiError(
            409, "issue_disposition_required", "Link an issue or record a distinct issue."
        )
    identifier = uuid5(run.call_id, f"review:{row['id']}")
    session.execute(insert(issues).values(id=identifier, call_id=run.call_id))
    return identifier


def _apply_disposition(
    session: Session,
    current: Principal,
    row: Any,
    run: Any,
    data: Disposition,
) -> dict[str, Any]:
    complaint_id = row["complaint_id"]
    transcript: UUID = session.execute(
        select(transcripts.c.id).where(transcripts.c.job_id == run.id)
    ).scalar_one()
    # The model artifact remains the original proposal after a human change.
    resolution = None
    if isinstance(data, Correction):
        if current.roles.isdisjoint(MANAGERS):
            permitted = assignable_evidence(row)
            if not evidence_within(data.evidence, permitted) or not source_evidence(
                session.connection(), transcript, permitted
            ):
                raise ApiError(
                    422, "invalid_evidence", "Evidence exceeds the assigned original excerpts."
                )
        candidate = Candidate(
            extraction_id=uuid4(),
            title=data.title,
            requested_action=data.requested_action,
            resolved=data.resolved,
            evidence=data.evidence,
        )
        primary, supporting, priority = data.primary, data.supporting, data.priority
    else:
        if complaint_id is None:
            raise ApiError(409, "invalid_proposal", "Provide a corrected evidence-backed proposal.")
        proposal = Proposal.model_validate(row["proposal"])
        candidate = proposal.candidate
        resolution = proposal.resolution
        if data.disposition in ("new", "distinct") and row["reason_code"] in {
            "alignment_review",
            "alignment_uncertain",
            "candidate_uncertain",
        }:
            raise ApiError(
                409, "invalid_proposal", "Correct the uncertain evidence-backed proposal."
            )
        primary, supporting, priority = (
            proposal.primary,
            tuple(proposal.supporting),
            proposal.priority,
        )
    verified = source_evidence(session.connection(), transcript, candidate.evidence)
    if not verified:
        raise ApiError(
            422, "invalid_evidence", "Evidence must reference this run's original transcript."
        )
    if candidate.resolved and data.disposition in ("new", "distinct"):
        raise ApiError(
            422,
            "invalid_disposition",
            "A resolved complaint requires an existing issue or no ticket.",
        )
    issue = _issue(session, current, row, run, data)
    if complaint_id is None:
        complaint_id = session.execute(
            insert(complaints)
            .values(
                call_id=run.call_id,
                job_id=run.id,
                transcript_id=transcript,
                extraction_id=candidate.extraction_id,
                issue_id=issue,
            )
            .returning(complaints.c.id)
        ).scalar_one()
        session.execute(
            update(human_reviews)
            .where(human_reviews.c.id == row["id"])
            .values(complaint_id=complaint_id)
        )
    elif issue is not None:
        session.execute(
            update(complaints).where(complaints.c.id == complaint_id).values(issue_id=issue)
        )
    previous = session.execute(
        select(complaint_revisions.c.revision, complaint_revisions.c.summary)
        .where(complaint_revisions.c.complaint_id == complaint_id)
        .order_by(complaint_revisions.c.revision.desc())
        .limit(1)
    ).one_or_none()
    summary = previous.summary if previous else None
    if (
        isinstance(data, Correction)
        and summary
        and not any(
            summary in verified[reference.segment_id].original_text[reference.start : reference.end]
            for reference in candidate.evidence
        )
    ):
        summary = None

    provenance = {"review_id": str(row["id"]), "policy_id": str(run.policy_id)}
    write_revision(
        session.connection(),
        complaint_id,
        transcript,
        candidate,
        revision=previous.revision + 1 if previous else 1,
        approved=True,
        actor=current.id,
        summary=summary,
        resolution=resolution,
        evidence_verified=True,
        provenance=provenance,
    )
    ticket = None
    if issue is not None:
        if data.disposition == "link":
            ticket = session.scalar(select(tickets.c.id).where(tickets.c.issue_id == issue))
        else:
            if primary is None:
                raise ApiError(409, "invalid_proposal", "Choose an eligible primary department.")
            primary_id, supporting_ids = require_active_route(
                session.connection(), run.policy_id, primary, supporting
            )
            ticket = open_ticket(
                session.connection(),
                issue=issue,
                complaint=complaint_id,
                primary=primary_id,
                supporting=supporting_ids,
                score=None,
                priority=priority,
                actor=current.id,
                provenance=provenance,
            )
    return {
        "disposition": data.disposition,
        "complaint_id": str(complaint_id),
        "issue_id": str(issue) if issue else None,
        "ticket_id": str(ticket) if ticket else None,
    }


def _close(
    session: Session,
    current: Principal,
    row: Any,
    now: datetime,
    state: Literal["APPROVED", "CORRECTED", "REJECTED"],
    data: Versioned,
) -> Review:
    run = session.execute(
        select(processing_jobs).where(processing_jobs.c.id == row["job_id"])
    ).one()
    if row["state"] != "OPEN" or run.state != "NEEDS_REVIEW":
        raise invalid_state()
    details: dict[str, Any] = {}
    if isinstance(data, Disposition):
        details = _apply_disposition(session, current, row, run, data)
    result = _save(session, current, row, state, data, {"state": state}, details)
    if not session.scalar(
        select(
            exists(
                select(human_reviews.c.id).where(
                    human_reviews.c.job_id == run.id,
                    human_reviews.c.state == "OPEN",
                )
            )
        )
    ):
        session.execute(
            update(processing_jobs)
            .where(processing_jobs.c.id == run.id)
            .values(state="COMPLETED", finished_at=now, version=run.version + 1)
        )
    return result


@router.post("/{review_id}/assign", responses=COMMAND_ERRORS)
async def assign_reviewer(
    request: Request,
    principal: CurrentPrincipal,
    review_id: UUID,
    data: ReviewerAssignment,
    idempotency_key: IdempotencyKey,
) -> Review:
    return await command(
        request,
        principal,
        review_id,
        "review.assign",
        Review,
        data,
        idempotency_key,
        lambda session, current: review_row(session, current, review_id, assign=True),
        lambda session, current, row, _: _assign(session, current, row, data),
    )


async def _resolve(
    request: Request,
    principal: Principal,
    review_id: UUID,
    data: Versioned,
    key: str,
    action: Literal["approve", "correct", "reject"],
    state: Literal["APPROVED", "CORRECTED", "REJECTED"],
) -> Review:
    return await command(
        request,
        principal,
        review_id,
        f"review.{action}",
        Review,
        data,
        key,
        lambda session, current: review_row(session, current, review_id),
        lambda session, current, row, now: _close(session, current, row, now, state, data),
    )


@router.post("/{review_id}/approve", responses=COMMAND_ERRORS)
async def approve(
    request: Request,
    principal: CurrentPrincipal,
    review_id: UUID,
    data: Disposition,
    idempotency_key: IdempotencyKey,
) -> Review:
    return await _resolve(
        request, principal, review_id, data, idempotency_key, "approve", "APPROVED"
    )


@router.post("/{review_id}/correct", responses=COMMAND_ERRORS)
async def correct(
    request: Request,
    principal: CurrentPrincipal,
    review_id: UUID,
    data: Correction,
    idempotency_key: IdempotencyKey,
) -> Review:
    return await _resolve(
        request, principal, review_id, data, idempotency_key, "correct", "CORRECTED"
    )


@router.post("/{review_id}/reject", responses=COMMAND_ERRORS)
async def reject(
    request: Request,
    principal: CurrentPrincipal,
    review_id: UUID,
    data: Versioned,
    idempotency_key: IdempotencyKey,
) -> Review:
    return await _resolve(
        request, principal, review_id, data, idempotency_key, "reject", "REJECTED"
    )


class ReviewReceipt(BaseModel):
    id: UUID
    state: Literal["APPROVED", "CORRECTED", "REJECTED"]
    version: int


@router.get("/{review_id}/receipt", responses=PAGE_ERRORS)
async def review_receipt(
    request: Request,
    principal: CurrentPrincipal,
    review_id: UUID,
    action: Literal["approve", "correct", "reject"],
    idempotency_key: IdempotencyKey,
) -> ReviewReceipt:
    principal.require(*MANAGERS, "ai_reviewer")
    keys = idempotency_keys.c
    async with request.app.state.database() as session:
        result = await session.scalar(
            select(keys.result).where(
                keys.principal_id == principal.id,
                keys.operation == f"review.{action}",
                keys.key == idempotency_key,
                keys.expires_at > func.clock_timestamp(),
                keys.result["id"].astext == str(review_id),
            )
        )
        if result is None:
            raise missing()
        return ReviewReceipt.model_validate(result)


class ReviewerChoice(BaseModel):
    id: UUID
    display_name: str | None


class DepartmentChoice(BaseModel):
    id: UUID
    code: str
    name: str


class IssueChoice(BaseModel):
    id: UUID
    ticket_id: UUID
    number: int


class ReviewHistory(Entity):
    actor_id: UUID
    action: str
    reason: str
    ticket_id: UUID | None


class ProposalView(BaseModel):
    title: str
    requested_action: str | None
    resolved: bool
    primary: str | None
    supporting: list[str]
    score: float | None
    priority: int


class ReviewWorkspace(BaseModel):
    review: Review
    call_id: UUID | None
    transcript_id: UUID | None
    proposal: ProposalView | None
    evidence: list[Excerpt]
    allowed_actions: list[Literal["assign", "approve", "correct", "reject"]]
    dispositions: list[Literal["new", "link", "distinct", "no_ticket"]]
    departments: list[DepartmentChoice]
    issues: list[IssueChoice]
    history: list[ReviewHistory]


def _excerpt_values(
    session: Session, transcript: UUID, refs: tuple[Evidence, ...]
) -> list[Excerpt]:
    segments = source_evidence(session.connection(), transcript, refs)
    if not segments:
        return []
    return [
        Excerpt(
            segment_id=ref.segment_id,
            start_offset=ref.start,
            end_offset=ref.end,
            start_ms=segments[ref.segment_id].start_ms,
            end_ms=segments[ref.segment_id].end_ms,
            text=segments[ref.segment_id].original_text[ref.start : ref.end],
        )
        for ref in refs
    ]


def _review_issue_choices(call_id: UUID) -> Select[Any]:
    return (
        select(issues.c.id, tickets.c.id.label("ticket_id"), tickets.c.number)
        .select_from(issues)
        .join(tickets, tickets.c.issue_id == issues.c.id)
        .join(department_assignments, department_assignments.c.issue_id == issues.c.id)
        .join(departments, departments.c.id == department_assignments.c.department_id)
        .where(
            issues.c.call_id == call_id,
            department_assignments.c.ended_at.is_(None),
            department_assignments.c.role == "PRIMARY",
            departments.c.active.is_(True),
        )
        .order_by(tickets.c.number)
    )


@router.get("/{review_id}/workspace", responses=PAGE_ERRORS)
async def review_workspace(
    request: Request,
    principal: CurrentPrincipal,
    review_id: UUID,
    include_history: bool = True,
    include_issues: bool = True,
) -> ReviewWorkspace:
    manager = not principal.roles.isdisjoint(MANAGERS)
    async with request.app.state.database() as session:
        record = await one(session, review_query(principal).where(human_reviews.c.id == review_id))
        run = await one(
            session, select(processing_jobs).where(processing_jobs.c.id == record["job_id"])
        )
        transcript = await session.scalar(
            select(transcripts.c.id).where(transcripts.c.job_id == run["id"])
        )
        original = record["proposal"]
        proposal = Proposal.model_validate(original) if "candidate" in original else None
        refs = assignable_evidence(record)
        evidence = await session.run_sync(_excerpt_values, transcript, refs) if transcript else []
        history = []
        eligible_issues = []
        if manager and include_issues:
            eligible_issues = [
                IssueChoice.model_validate(row)
                for row in (await session.execute(_review_issue_choices(run["call_id"]))).mappings()
            ]
        if manager and include_history:
            for action in (
                await session.execute(
                    select(review_actions)
                    .where(review_actions.c.review_id == review_id)
                    .order_by(review_actions.c.created_at, review_actions.c.id)
                )
            ).mappings():
                history.append(
                    ReviewHistory.model_validate(
                        {
                            **action,
                            "ticket_id": action["details"].get("ticket_id"),
                        }
                    )
                )
        output = ReviewWorkspace(
            review=Review.model_validate(record),
            call_id=run["call_id"] if manager else None,
            transcript_id=transcript,
            proposal=ProposalView(
                title=proposal.candidate.title,
                requested_action=proposal.candidate.requested_action,
                resolved=proposal.candidate.resolved,
                primary=proposal.primary,
                supporting=proposal.supporting,
                score=proposal.score,
                priority=proposal.priority,
            )
            if proposal
            else None,
            evidence=evidence,
            allowed_actions=[],
            dispositions=[],
            departments=[],
            issues=eligible_issues,
            history=history,
        )
        if record["state"] != "OPEN":
            return output
        if manager:
            output.allowed_actions.append("assign")
        if run["state"] != "NEEDS_REVIEW":
            return output
        output.allowed_actions.append("reject")
        if evidence and proposal:
            output.allowed_actions.append("approve")
        can_correct = bool(evidence) or (
            manager
            and transcript is not None
            and await session.scalar(
                select(
                    exists(
                        select(transcript_segments.c.id).where(
                            transcript_segments.c.transcript_id == transcript,
                        )
                    )
                )
            )
        )
        if can_correct:
            output.allowed_actions.append("correct")
        if evidence or can_correct:
            output.dispositions = ["link", "no_ticket"]
            previous = await session.scalar(
                select(exists(select(issues.c.id).where(issues.c.call_id == run["call_id"])))
            )
            if run["run_number"] == 1 and not previous:
                output.dispositions.insert(0, "new")
            if manager:
                output.dispositions.append("distinct")
            policy = await session.scalar(
                select(routing_policies.c.snapshot).where(routing_policies.c.id == run["policy_id"])
            )
            pinned = {entry["code"]: UUID(entry["id"]) for entry in policy["departments"]}
            dept = departments.c
            rows = await session.execute(
                select(dept.id, dept.name, dept.code)
                .where(dept.active.is_(True), dept.id.in_(pinned.values()))
                .order_by(dept.name, dept.id)
            )
            output.departments = [
                DepartmentChoice(id=row.id, name=row.name, code=row.code)
                for row in rows
                if pinned.get(row.code) == row.id
            ]
        return output


@router.get("/{review_id}/history", responses=PAGE_ERRORS)
async def page_review_history(
    request: Request,
    principal: CurrentPrincipal,
    review_id: UUID,
    cursor: PageCursor | None = None,
    limit: PageSize = 25,
) -> Page[ReviewHistory]:
    async with history_snapshot(request, principal) as (session, current):
        current.require(*MANAGERS)
        await one(session, review_query(current).where(human_reviews.c.id == review_id))
        action = review_actions.c
        return await _page(
            session,
            select(
                action.id,
                action.actor_id,
                action.action,
                action.reason,
                action.created_at,
                action.details["ticket_id"].astext.label("ticket_id"),
            ).where(action.review_id == review_id),
            action,
            ReviewHistory,
            context=history_context("review-history", current, review_id),
            cursor=cursor,
            limit=limit,
            oldest_first=True,
        )


@router.get("/{review_id}/eligible-issues", responses=PAGE_ERRORS)
async def page_review_issues(
    request: Request,
    principal: CurrentPrincipal,
    review_id: UUID,
    cursor: PageCursor | None = None,
    limit: PageSize = 25,
) -> Page[IssueChoice]:
    async with history_snapshot(request, principal) as (session, current):
        current.require(*MANAGERS)
        record = await one(session, review_query(current).where(human_reviews.c.id == review_id))
        run = await one(
            session,
            select(processing_jobs.c.call_id).where(processing_jobs.c.id == record["job_id"]),
        )
        context = history_context("review-eligible-issues", current, review_id, run["call_id"])
        query = _review_issue_choices(run["call_id"])
        if cursor is not None:
            query = query.where(tickets.c.number > decode_ordinal(context, cursor))
        rows = (await session.execute(query.limit(limit + 1))).mappings().all()
        items = [IssueChoice.model_validate(row) for row in rows[:limit]]
        return Page(
            items=items,
            next_cursor=ordinal_cursor(context, items[-1].number) if len(rows) > limit else None,
        )


@router.get("/{review_id}/eligible-reviewers")
async def list_eligible_reviewers(
    request: Request,
    principal: CurrentPrincipal,
    review_id: UUID,
    after: UUID | None = None,
    limit: PageSize = 25,
) -> list[ReviewerChoice]:
    principal.require(*MANAGERS)
    async with request.app.state.database() as session:
        await one(
            session,
            review_query(principal).where(
                human_reviews.c.id == review_id, human_reviews.c.state == "OPEN"
            ),
        )
        query = reviewer_candidates().order_by(users.c.id).limit(limit)
        if after is not None:
            query = query.where(users.c.id > after)
        return [
            ReviewerChoice.model_validate(row) for row in (await session.execute(query)).mappings()
        ]
