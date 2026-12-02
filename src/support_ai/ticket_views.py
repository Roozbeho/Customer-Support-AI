"""Ticket workspaces and eligible assignees under the existing command policy."""

from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from support_ai.auth import CurrentPrincipal, Principal, forbidden
from support_ai.catalog import (
    MANAGERS,
    PAGE_ERRORS,
    Entity,
    Page,
    PageCursor,
    PageSize,
    _page,
    history_context,
    history_snapshot,
)
from support_ai.persistence.schema_v1 import (
    complaint_revisions,
    complaints,
    department_assignments,
    departments,
    tickets,
    users,
)
from support_ai.support_commands import (
    Sequence,
    States,
    assignee_candidates,
    invalid_state,
    ticket_action_allowed,
)
from support_ai.support_views import (
    Ticket,
    complaint_query,
    department_scope,
    missing,
    one,
    ticket_query,
)

router = APIRouter(prefix="/api/v1/tickets", tags=["ticket workspaces"])
_TERMINAL = ("CLOSED", "REJECTED")


class AssignmentView(BaseModel):
    id: UUID
    code: str
    name: str
    role: Literal["PRIMARY", "SUPPORTING"]
    active: bool


class AssigneeChoice(BaseModel):
    id: UUID
    display_name: str | None


class TicketWorkspace(BaseModel):
    ticket: Ticket
    departments: list[AssignmentView]
    related_complaints: list[UUID]
    allowed_transitions: list[States]
    can_assign: bool
    can_edit: bool
    assignee: AssigneeChoice | None


async def ticket_context(
    session: AsyncSession, principal: Principal, ticket_id: UUID
) -> tuple[Any, bool, bool]:
    row = await one(session, ticket_query(principal).where(tickets.c.id == ticket_id))
    manager = not principal.roles.isdisjoint(MANAGERS)
    primary = manager or bool(
        await session.scalar(select(department_scope(row["issue_id"], principal, primary=True)))
    )
    return row, manager, primary


@router.get("/{ticket_id}/workspace", responses=PAGE_ERRORS)
async def ticket_workspace(
    request: Request,
    principal: CurrentPrincipal,
    ticket_id: UUID,
    include_related_complaints: bool = True,
) -> TicketWorkspace:
    async with request.app.state.database() as session:
        row, manager, primary = await ticket_context(session, principal, ticket_id)
        assignment = department_assignments.c
        dept = departments.c
        query = (
            select(dept.id, dept.name, dept.code, dept.active, assignment.role)
            .join(department_assignments, assignment.department_id == dept.id)
            .where(assignment.issue_id == row["issue_id"], assignment.ended_at.is_(None))
            .order_by(assignment.role, dept.name)
        )
        if not manager:
            query = query.where(dept.id.in_(principal.departments), dept.active.is_(True))
        visible = [
            AssignmentView.model_validate(item)
            for item in (await session.execute(query)).mappings()
        ]
        related = []
        if include_related_complaints:
            related = list(
                await session.scalars(
                    related_complaints_query(principal, row["issue_id"])
                    .with_only_columns(complaints.c.id)
                    .order_by(complaints.c.created_at, complaints.c.id)
                )
            )
        transitions: list[States] = []
        if ticket_action_allowed(principal, row, "transition", primary_scope=primary):
            transitions = sorted(
                state
                for state in Sequence.get(row["state"], set())
                if (manager or state != "REJECTED")
            )
        assignee = None
        if row["assignee_id"] is not None and primary:
            assignee = (
                (
                    await session.execute(
                        select(users.c.id, users.c.display_name).where(
                            users.c.id == row["assignee_id"]
                        )
                    )
                )
                .mappings()
                .one_or_none()
            )
        return TicketWorkspace(
            ticket=Ticket.model_validate(row),
            departments=visible,
            related_complaints=related,
            allowed_transitions=transitions,
            can_edit=manager and row["state"] not in _TERMINAL,
            can_assign=(
                row["state"] not in _TERMINAL
                and ticket_action_allowed(principal, row, "assign", primary_scope=primary)
            ),
            assignee=AssigneeChoice.model_validate(assignee) if assignee else None,
        )


def related_complaints_query(principal: Principal, issue_id: UUID) -> Select[Any]:
    return complaint_query(principal).where(
        complaints.c.issue_id == issue_id, complaint_revisions.c.approved.is_(True)
    )


class ComplaintReference(BaseModel):
    id: UUID


@router.get("/{ticket_id}/complaints", responses=PAGE_ERRORS)
async def page_ticket_complaints(
    request: Request,
    principal: CurrentPrincipal,
    ticket_id: UUID,
    cursor: PageCursor | None = None,
    limit: PageSize = 25,
) -> Page[ComplaintReference]:
    async with history_snapshot(request, principal) as (session, current):
        ticket = await one(session, ticket_query(current).where(tickets.c.id == ticket_id))
        page = await _page(
            session,
            related_complaints_query(current, ticket["issue_id"]).with_only_columns(
                complaints.c.id, complaints.c.created_at
            ),
            complaints.c,
            Entity,
            context=history_context("ticket-complaints", current, ticket_id),
            cursor=cursor,
            limit=limit,
            oldest_first=True,
        )
        return Page(
            items=[ComplaintReference(id=item.id) for item in page.items],
            next_cursor=page.next_cursor,
        )


@router.get("/{ticket_id}/eligible-assignees")
async def ticket_assignees(
    request: Request,
    principal: CurrentPrincipal,
    ticket_id: UUID,
    after: UUID | None = None,
    limit: PageSize = 25,
) -> list[AssigneeChoice]:
    async with request.app.state.database() as session:
        row, _, primary = await ticket_context(session, principal, ticket_id)
        if not ticket_action_allowed(principal, row, "assign", primary_scope=primary):
            raise forbidden()
        if row["state"] in _TERMINAL:
            raise invalid_state()
        dept = await session.scalar(
            select(department_assignments.c.department_id)
            .join(departments, departments.c.id == department_assignments.c.department_id)
            .where(
                department_assignments.c.issue_id == row["issue_id"],
                department_assignments.c.role == "PRIMARY",
                department_assignments.c.ended_at.is_(None),
                departments.c.active.is_(True),
            )
        )
        if dept is None:
            raise missing()
        query = assignee_candidates(dept).order_by(users.c.id).limit(limit)
        if after is not None:
            query = query.where(users.c.id > after)
        return [
            AssigneeChoice.model_validate(item)
            for item in (await session.execute(query)).mappings()
        ]
