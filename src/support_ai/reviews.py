"""Review assignment and evidence-preserving dispositions."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID, uuid4, uuid5

from fastapi import APIRouter, Request
from pydantic import Field, model_validator
from sqlalchemy import exists, insert, select, update
from sqlalchemy.orm import Session

from support_ai.auth import CurrentPrincipal, Principal
from support_ai.catalog import MANAGERS, Code
from support_ai.errors import ApiError
from support_ai.identity import IdempotencyKey
from support_ai.persistence.schema_v1 import (
    complaint_revisions,
    complaints,
    department_assignments,
    departments,
    human_reviews,
    issues,
    processing_jobs,
    review_actions,
    tickets,
    transcripts,
    user_roles,
    users,
)
from support_ai.providers import Candidate, Evidence, ShortText
from support_ai.support_commands import (
    ReviewerAssignment,
    Versioned,
    command,
    invalid_state,
    review_row,
)
from support_ai.support_views import Review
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


def _assign(session: Session, current: Principal, row: Any, data: ReviewerAssignment) -> Review:
    if row["state"] != "OPEN":
        raise invalid_state()
    if (
        data.reviewer_id is not None
        and session.scalar(
            select(users.c.id)
            .join(user_roles, user_roles.c.user_id == users.c.id)
            .where(
                users.c.id == data.reviewer_id,
                users.c.active.is_(True),
                user_roles.c.role_code == "ai_reviewer",
            )
            .with_for_update(of=users)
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


@router.post("/{review_id}/assign")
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


@router.post("/{review_id}/approve")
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


@router.post("/{review_id}/correct")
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


@router.post("/{review_id}/reject")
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
