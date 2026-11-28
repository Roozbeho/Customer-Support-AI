"""Ticket and review effects committed with the fenced routing stage."""

import json
from datetime import datetime
from typing import Any, Literal, cast
from uuid import UUID, uuid5

from pydantic import BaseModel
from sqlalchemy import Connection, Row, insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from support_ai.errors import ApiError
from support_ai.persistence.schema_v1 import (
    audit_logs,
    complaint_evidence,
    complaint_revisions,
    complaints,
    department_assignments,
    departments,
    human_reviews,
    issues,
    notifications,
    processing_jobs,
    routing_policies,
    ticket_status_history,
    tickets,
    transcript_segments,
)
from support_ai.providers import Candidate, Evidence


class Proposal(BaseModel):
    candidate: Candidate
    primary: str | None
    supporting: list[str]
    score: float | None
    valid_evidence: bool
    review_reason: str | None
    priority: int
    resolution: Literal["resolved", "unresolved", "unknown"] | None = None


class Route(BaseModel):
    transcript_id: UUID
    policy_version: UUID
    review_reason: str | None
    proposals: list[Proposal]


def source_evidence(
    db: Connection, transcript: UUID, references: tuple[Evidence, ...]
) -> dict[UUID, Row[Any]]:
    rows = {
        row.id: row
        for row in db.execute(
            select(transcript_segments).where(
                transcript_segments.c.transcript_id == transcript,
                transcript_segments.c.id.in_({ref.segment_id for ref in references}),
            )
        )
    }
    if references and all(
        ref.segment_id in rows and ref.end <= len(rows[ref.segment_id].original_text)
        for ref in references
    ):
        return rows
    return {}


def eligible_departments(db: Connection, policy: UUID, codes: tuple[str, ...]) -> dict[str, UUID]:
    snapshot = db.execute(
        select(routing_policies.c.snapshot).where(routing_policies.c.id == policy)
    ).scalar_one()
    allowed = {entry["code"]: UUID(entry["id"]) for entry in snapshot["departments"]}
    rows = db.execute(
        select(departments.c.id, departments.c.code, departments.c.active)
        .where(departments.c.code.in_(codes))
        .order_by(departments.c.id)
        .with_for_update()
    )
    return {row.code: row.id for row in rows if row.active and allowed.get(row.code) == row.id}


def write_revision(
    db: Connection,
    complaint: UUID,
    transcript: UUID,
    candidate: Candidate,
    *,
    revision: int,
    approved: bool,
    actor: UUID | None,
    summary: str | None,
    evidence_verified: bool,
    provenance: dict[str, Any],
    resolution: Literal["resolved", "unresolved", "unknown"] | None = None,
) -> UUID:
    identifier = db.execute(
        insert(complaint_revisions)
        .values(
            complaint_id=complaint,
            transcript_id=transcript,
            revision=revision,
            title=candidate.title,
            requested_action=candidate.requested_action,
            resolution=resolution or ("resolved" if candidate.resolved else "unresolved"),
            approved=approved,
            actor_id=actor,
            summary=summary,
            provenance=provenance,
        )
        .returning(complaint_revisions.c.id)
    ).scalar_one()
    if evidence_verified:
        db.execute(
            insert(complaint_evidence),
            [
                {
                    "revision_id": identifier,
                    "transcript_id": transcript,
                    "segment_id": segment_id,
                    "start_offset": start,
                    "end_offset": end,
                }
                for segment_id, start, end in dict.fromkeys(
                    (ref.segment_id, ref.start, ref.end) for ref in candidate.evidence
                )
            ],
        )
    return cast(UUID, identifier)


def open_ticket(
    db: Connection,
    *,
    issue: UUID,
    complaint: UUID,
    primary: UUID,
    supporting: tuple[UUID, ...],
    score: float | None,
    priority: int,
    actor: UUID | None,
    provenance: dict[str, Any],
) -> UUID:
    existing = db.scalar(select(tickets.c.id).where(tickets.c.issue_id == issue))
    if existing is not None:
        return cast(UUID, existing)
    db.execute(
        insert(department_assignments),
        [
            {
                "issue_id": issue,
                "department_id": department,
                "complaint_id": complaint,
                "role": role,
                "confidence": score if role == "PRIMARY" else None,
                "provenance": provenance,
            }
            for department, role in (
                (primary, "PRIMARY"),
                *((value, "SUPPORTING") for value in supporting),
            )
        ],
    )
    ticket = db.execute(
        insert(tickets)
        .values(issue_id=issue, priority=priority, state="OPEN")
        .returning(tickets.c.id)
    ).scalar_one()
    db.execute(
        insert(ticket_status_history).values(
            ticket_id=ticket,
            action="CREATED",
            state="OPEN",
            actor_id=actor,
            reason="validated_complaint",
        )
    )
    db.execute(
        insert(notifications).values(
            ticket_id=ticket, kind="ticket_opened", body={"synthetic": True}
        )
    )
    return cast(UUID, ticket)


def _review(
    db: Connection, job: UUID, complaint: UUID | None, reason: str, proposal: dict[str, Any]
) -> None:
    db.execute(
        insert(human_reviews).values(
            job_id=job,
            complaint_id=complaint,
            reason_code=reason,
            proposal=proposal,
            state="OPEN",
        )
    )


def apply_route(
    db: Connection,
    *,
    job: UUID,
    call: UUID,
    artifact: UUID,
    correlation: str,
    result: dict[str, object],
    summaries: dict[UUID, str],
    now: datetime,
) -> None:
    route = Route.model_validate(result)
    real_provider = (
        db.scalar(select(processing_jobs.c.pipeline_version).where(processing_jobs.c.id == job))
        == "real-v1"
    )
    codes = tuple(
        sorted(
            {
                code
                for proposal in route.proposals
                for code in (proposal.primary, *proposal.supporting)
                if code is not None
            }
        )
    )
    eligible = eligible_departments(db, route.policy_version, codes)
    needs_review = route.review_reason is not None
    if route.review_reason is not None:
        _review(db, job, None, route.review_reason, {"transcript_id": str(route.transcript_id)})
    for proposal in route.proposals:
        candidate = proposal.candidate
        evidence = source_evidence(db, route.transcript_id, candidate.evidence)
        reason = proposal.review_reason
        if not evidence or not proposal.valid_evidence:
            reason = "invalid_evidence"
        if reason is None and proposal.score is None:
            reason = "missing_department_score"
        if reason is None and (
            proposal.primary not in eligible
            or any(code not in eligible for code in proposal.supporting)
        ):
            reason = "inactive_department"
        if reason is None and real_provider:
            reason = "real_requires_review"
        issue = None
        if reason is None:
            coordinates = sorted(
                {
                    (evidence[ref.segment_id].ordinal, ref.start, ref.end)
                    for ref in candidate.evidence
                }
            )
            issue = uuid5(call, json.dumps(coordinates))
            db.execute(pg_insert(issues).values(id=issue, call_id=call).on_conflict_do_nothing())
        complaint = db.execute(
            insert(complaints)
            .values(
                call_id=call,
                job_id=job,
                transcript_id=route.transcript_id,
                extraction_id=candidate.extraction_id,
                issue_id=issue,
            )
            .returning(complaints.c.id)
        ).scalar_one()
        provenance = {"route_artifact": str(artifact), "policy_id": str(route.policy_version)}
        write_revision(
            db,
            complaint,
            route.transcript_id,
            candidate,
            revision=1,
            approved=issue is not None,
            actor=None,
            summary=summaries.get(candidate.extraction_id),
            resolution=proposal.resolution,
            evidence_verified=bool(evidence),
            provenance=provenance,
        )
        if reason is not None:
            needs_review = True
            _review(db, job, complaint, reason, proposal.model_dump(mode="json"))
        elif issue is not None and proposal.primary is not None:
            ticket = open_ticket(
                db,
                issue=issue,
                complaint=complaint,
                primary=eligible[proposal.primary],
                supporting=tuple(eligible[code] for code in proposal.supporting),
                score=proposal.score,
                priority=proposal.priority,
                actor=None,
                provenance=provenance,
            )
            db.execute(
                insert(audit_logs).values(
                    action="ticket.route",
                    resource_type="ticket",
                    resource_id=ticket,
                    correlation_id=correlation,
                    details={"job_id": str(job)},
                )
            )
    db.execute(
        update(processing_jobs)
        .where(processing_jobs.c.id == job)
        .values(
            state="NEEDS_REVIEW" if needs_review else "COMPLETED",
            finished_at=now,
            version=processing_jobs.c.version + 1,
        )
    )


def require_active_route(
    db: Connection, policy: UUID, primary: str, supporting: tuple[str, ...]
) -> tuple[UUID, tuple[UUID, ...]]:
    eligible = eligible_departments(db, policy, (primary, *supporting))
    if len(eligible) != len(supporting) + 1:
        raise ApiError(409, "inactive_department", "A department is unavailable for this policy.")
    return eligible[primary], tuple(eligible[code] for code in supporting)
