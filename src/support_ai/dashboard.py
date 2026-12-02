"""Scoped dashboard counts over the same records the support lists expose."""

from collections import Counter
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy import Date, Select, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from support_ai.auth import CurrentPrincipal
from support_ai.catalog import MANAGERS
from support_ai.errors import ApiError
from support_ai.persistence.schema_v1 import (
    calls,
    complaints,
    department_assignments,
    departments,
    human_reviews,
    processing_jobs,
    tickets,
)
from support_ai.support_views import (
    DEPARTMENT_ROLES,
    _calls,
    _created_between,
    call_in_department,
    check_department_filter,
    complaint_query,
    issue_in_department,
    latest_job_column,
    review_in_department,
    review_query,
    ticket_query,
)

router = APIRouter(prefix="/api/v1", tags=["overview"])
BUSINESS_ZONE = ZoneInfo("Asia/Tehran")


class DailyCount(BaseModel):
    day: date
    count: int


class Counts(BaseModel):
    total: int
    states: dict[str, int]
    daily: list[DailyCount]


class Workload(BaseModel):
    department_id: UUID
    name: str
    primary: int
    supporting: int


class Dashboard(BaseModel):
    date_from: date
    date_to: date
    window_from: datetime
    window_before: datetime
    timezone: str = BUSINESS_ZONE.key
    calls: Counts | None = None
    complaints: Counts | None = None
    tickets: Counts
    reviews: Counts | None = None
    workload: list[Workload]
    unassigned_tickets: int
    my_tickets: int


def window(first: date | None, last: date | None) -> tuple[list[date], datetime, datetime]:
    last = last or datetime.now(BUSINESS_ZONE).date()
    first = first or date.fromordinal(max(2, last.toordinal() - 29))
    span = (last - first).days
    if not 0 <= span < 90 or first == date.min or last == date.max:
        raise ApiError(422, "invalid_date_range", "Choose up to 90 consecutive business dates.")
    days = [first + timedelta(days=offset) for offset in range(span + 1)]
    start = datetime.combine(first, time(), BUSINESS_ZONE).astimezone(UTC)
    end = datetime.combine(last + timedelta(days=1), time(), BUSINESS_ZONE).astimezone(UTC)
    return days, start, end


async def _counts(
    session: AsyncSession,
    query: Select[Any],
    dates: list[date],
    timestamp: Any,
    state: Any,
) -> Counts:
    day = cast(func.timezone(BUSINESS_ZONE.key, timestamp), Date).label("day")
    query = query.with_only_columns(
        day, state.label("state"), func.count(), maintain_column_froms=True
    )
    daily: Counter[date] = Counter()
    states: Counter[str] = Counter()
    for business_day, label, count in await session.execute(query.group_by(day, "state")):
        daily[business_day] += count
        if label is not None:
            states[label] += count
    return Counts(
        total=daily.total(),
        daily=[DailyCount(day=day, count=daily[day]) for day in dates],
        states=dict(states),
    )


@router.get("/dashboard", response_model_exclude_none=True)
async def dashboard(
    request: Request,
    principal: CurrentPrincipal,
    date_from: date | None = None,
    date_to: date | None = None,
    department_id: UUID | None = None,
) -> Dashboard:
    principal.require(*MANAGERS, *DEPARTMENT_ROLES)
    manager = not principal.roles.isdisjoint(MANAGERS)
    dates, start, end = window(date_from, date_to)
    selected = department_assignments.c
    scoped_tickets = _created_between(ticket_query(principal), tickets.c.created_at, start, end)
    scoped_complaints = _created_between(
        complaint_query(principal), complaints.c.created_at, start, end
    )
    scoped_complaints = scoped_complaints.where(
        complaints.c.job_id == latest_job_column(processing_jobs.c.id, complaints.c.call_id)
    )
    if department_id is not None:
        scoped_tickets = scoped_tickets.where(
            issue_in_department(tickets.c.issue_id, department_id)
        )
        scoped_complaints = scoped_complaints.where(
            issue_in_department(complaints.c.issue_id, department_id)
        )
    issue_cohort = scoped_tickets.with_only_columns(tickets.c.issue_id).subquery()
    workload = (
        select(
            departments.c.id,
            departments.c.name,
            func.count().filter(selected.role == "PRIMARY"),
            func.count().filter(selected.role == "SUPPORTING"),
        )
        .join(department_assignments, selected.department_id == departments.c.id)
        .join(issue_cohort, issue_cohort.c.issue_id == selected.issue_id)
        .where(departments.c.active.is_(True), selected.ended_at.is_(None))
        .group_by(departments.c.id, departments.c.name)
        .order_by(departments.c.name, departments.c.id)
    )
    if department_id is not None:
        workload = workload.where(departments.c.id == department_id)
    if not manager:
        workload = workload.where(departments.c.id.in_(principal.departments))
    else:
        workload = workload.where(selected.role == "PRIMARY")

    async with request.app.state.database() as session:
        if department_id is not None:
            await check_department_filter(session, principal, department_id)
        call_counts = review_counts = None
        if manager:
            call_scope = _created_between(_calls(principal), calls.c.recorded_at, start, end)
            review_scope = _created_between(
                review_query(principal), human_reviews.c.created_at, start, end
            )
            if department_id is not None:
                call_scope = call_scope.where(call_in_department(department_id))
                review_scope = review_scope.where(review_in_department(department_id))
            call_counts = await _counts(
                session,
                call_scope,
                dates,
                calls.c.recorded_at,
                latest_job_column(processing_jobs.c.state, calls.c.id),
            )
            review_counts = await _counts(
                session,
                review_scope,
                dates,
                human_reviews.c.created_at,
                human_reviews.c.state,
            )
        unassigned, mine = (
            await session.execute(
                scoped_tickets.with_only_columns(
                    func.count().filter(tickets.c.assignee_id.is_(None)),
                    func.count().filter(tickets.c.assignee_id == principal.id),
                    maintain_column_froms=True,
                )
            )
        ).one()
        return Dashboard(
            date_from=dates[0],
            date_to=dates[-1],
            window_from=start,
            window_before=end,
            calls=call_counts,
            complaints=await _counts(
                session,
                scoped_complaints,
                dates,
                complaints.c.created_at,
                scoped_complaints.selected_columns.resolution,
            ),
            tickets=await _counts(
                session, scoped_tickets, dates, tickets.c.created_at, tickets.c.state
            ),
            reviews=review_counts,
            workload=[
                Workload(department_id=identity, name=name, primary=primary, supporting=supporting)
                for identity, name, primary, supporting in await session.execute(workload)
            ],
            unassigned_tickets=unassigned,
            my_tickets=mine,
        )
