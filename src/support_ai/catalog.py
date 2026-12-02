"""Customer, department and immutable routing policy endpoints."""

import base64
import binascii
import hashlib
import json
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import Select, delete, func, insert, select, text, tuple_, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from support_ai.auth import CurrentPrincipal, Principal, load_principal
from support_ai.errors import ApiError, ErrorResponse
from support_ai.identity import IdempotencyKey
from support_ai.persistence.schema_v1 import (
    audit_logs,
    customers,
    departments,
    idempotency_keys,
    ingest_sources,
    policy_activation,
    routing_policies,
)

router = APIRouter(prefix="/api/v1", tags=["catalog"])
MANUAL_SOURCE = UUID("7d295cdf-9df7-48ad-b032-827f503e7138")
MANAGERS = ("super_admin", "support_manager")
CATALOG_LOCK = text("SELECT pg_advisory_xact_lock(481353, 3)")
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
Code = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,47}$")]
FieldName = Annotated[str, StringConstraints(min_length=1, max_length=48)]
FieldValue = Annotated[str, StringConstraints(max_length=512)]
CustomerMetadata = Annotated[dict[FieldName, FieldValue], Field(max_length=20)]
PageSize = Annotated[int, Field(ge=1, le=100)]
PageCursor = Annotated[str, Field(min_length=1, max_length=512)]
PAGE_ERRORS: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
}


class CustomerCreate(BaseModel):
    display_name: Name
    source_id: UUID = MANUAL_SOURCE
    external_id: Annotated[str, StringConstraints(min_length=1, max_length=128)] | None = None
    metadata: CustomerMetadata = Field(default_factory=dict)


class CustomerChange(BaseModel):
    expected_version: int = Field(ge=1)
    display_name: Name | None = None
    metadata: CustomerMetadata | None = None
    archived: bool | None = None


class Entity(BaseModel):
    id: UUID
    created_at: datetime


class Customer(Entity):
    source_id: UUID
    display_name: str
    external_id: str | None
    metadata: dict[str, str]
    archived_at: datetime | None
    updated_at: datetime
    version: int


class DepartmentCreate(BaseModel):
    code: Code
    name: Name
    description: Text
    responsibilities: Text
    routing_instructions: Text
    active: bool = True


class DepartmentChange(BaseModel):
    expected_version: int = Field(ge=1)
    name: Name | None = None
    description: Text | None = None
    responsibilities: Text | None = None
    routing_instructions: Text | None = None
    active: bool | None = None


class Department(Entity):
    code: str
    name: str
    description: str
    responsibilities: str
    routing_instructions: str
    active: bool
    updated_at: datetime
    version: int


class PolicyCreate(BaseModel):
    name: Name
    threshold: float = Field(ge=0, le=1, allow_inf_nan=False)
    department_codes: set[Code] = Field(min_length=1, max_length=100)


class Policy(Entity):
    revision: int
    snapshot: dict[str, Any]
    active: bool


class Page[T](BaseModel):
    items: list[T]
    next_cursor: str | None


def _not_found() -> ApiError:
    return ApiError(404, "not_found", "Resource not found.")


def _check_version(actual: int, expected: int) -> None:
    if actual != expected:
        raise ApiError(409, "version_conflict", "Resource was changed.")


def _cursor(context: str, item: Entity) -> str:
    payload = json.dumps([context, item.created_at.isoformat(), item.id.hex]).encode()
    return base64.urlsafe_b64encode(payload).decode().rstrip("=")


def _decode_cursor(context: str, cursor: str) -> tuple[datetime, UUID]:
    try:
        if not 1 <= len(cursor) <= 512:
            raise ValueError
        scope, timestamp, identifier = json.loads(
            base64.b64decode(cursor + "=" * (-len(cursor) % 4), altchars=b"-_", validate=True)
        )
        timestamp = datetime.fromisoformat(timestamp)
        uuid = UUID(hex=identifier)
        if scope != context or timestamp.tzinfo is None or identifier != uuid.hex:
            raise ValueError
        return timestamp, uuid
    except (ValueError, TypeError, AttributeError, binascii.Error):
        raise ApiError(422, "invalid_cursor", "Cursor does not match this listing.") from None


def extended_cursor_context(legacy: str, *filters: object) -> str:
    normalized = [
        value.astimezone(UTC) if isinstance(value, datetime) and value.tzinfo else value
        for value in filters
    ]
    encoded = json.dumps([legacy, *normalized], default=str, separators=(",", ":")).encode()
    return "v2:" + hashlib.sha256(encoded).hexdigest()


@asynccontextmanager
async def history_snapshot(
    request: Request, principal: Principal
) -> AsyncIterator[tuple[AsyncSession, Principal]]:
    async with request.app.state.database.begin() as session:
        await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"))
        yield session, await load_principal(session, principal.identity)


def history_context(operation: str, principal: Principal, *scope: object) -> str:
    return extended_cursor_context(
        "history-v1",
        operation,
        principal.id,
        sorted(principal.roles),
        sorted(principal.departments),
        *scope,
    )


def ordinal_cursor(context: str, position: int) -> str:
    return base64.urlsafe_b64encode(json.dumps([context, position]).encode()).decode().rstrip("=")


def decode_ordinal(context: str, cursor: str) -> int:
    try:
        scope, position = json.loads(
            base64.b64decode(cursor + "=" * (-len(cursor) % 4), altchars=b"-_", validate=True)
        )
        if scope != context or type(position) is not int or not 0 <= position < 2**63:
            raise ValueError
        return position
    except (ValueError, TypeError, binascii.Error):
        raise ApiError(422, "invalid_cursor", "Cursor does not match this listing.") from None


async def _page[T: Entity](
    session: AsyncSession,
    query: Select[Any],
    columns: Any,
    model: type[T],
    *,
    context: str,
    cursor: str | None,
    limit: int,
    oldest_first: bool = False,
) -> Page[T]:
    position = tuple_(columns.created_at, columns.id)
    if cursor is not None:
        timestamp, identifier = _decode_cursor(context, cursor)
        edge = (timestamp, identifier)
        query = query.where(position > edge if oldest_first else position < edge)
    order = (
        (columns.created_at.asc(), columns.id.asc())
        if oldest_first
        else (columns.created_at.desc(), columns.id.desc())
    )
    query = query.order_by(*order).limit(limit + 1)
    rows = (await session.execute(query)).mappings().all()
    items = [model.model_validate(row) for row in rows[:limit]]
    next_cursor = _cursor(context, items[-1]) if len(rows) > limit else None
    return Page(items=items, next_cursor=next_cursor)


async def _command[T: Entity](
    request: Request,
    principal: CurrentPrincipal,
    operation: str,
    model: type[T],
    action: Callable[[AsyncSession], Awaitable[T]],
    *,
    key: str | None = None,
    payload: dict[str, Any] | None = None,
) -> T:
    principal.require(*MANAGERS)
    fingerprint = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    try:
        async with request.app.state.database.begin() as session:
            await session.execute(CATALOG_LOCK)
            current = await load_principal(session, principal.identity)
            current.require(*MANAGERS)
            scope = (
                idempotency_keys.c.principal_id == current.id,
                idempotency_keys.c.operation == operation,
                idempotency_keys.c.key == key,
            )
            if key is not None:
                replay = (
                    await session.execute(select(idempotency_keys).where(*scope))
                ).one_or_none()
                if replay is not None and replay.expires_at > datetime.now(UTC):
                    if replay.fingerprint != fingerprint:
                        raise ApiError(409, "idempotency_conflict", "Idempotency key conflicts.")
                    return model.model_validate(replay.result)
                if replay is not None:
                    await session.execute(delete(idempotency_keys).where(*scope))
            result = await action(session)
            if key is not None:
                await session.execute(
                    insert(idempotency_keys).values(
                        principal_id=current.id,
                        operation=operation,
                        key=key,
                        fingerprint=fingerprint,
                        fingerprint_version=1,
                        result=result.model_dump(mode="json"),
                        expires_at=datetime.now(UTC) + timedelta(hours=24),
                    )
                )
            await session.execute(
                insert(audit_logs).values(
                    actor_id=current.id,
                    action=operation,
                    resource_type=model.__name__.lower(),
                    resource_id=result.id,
                    correlation_id=request.state.request_id,
                )
            )
            return result
    except IntegrityError:
        raise ApiError(
            409, "catalog_conflict", "Catalog data conflicts with an existing resource."
        ) from None


@router.get("/customers")
async def list_customers(
    request: Request,
    principal: CurrentPrincipal,
    source_id: UUID | None = None,
    active: bool | None = None,
    cursor: str | None = None,
    limit: PageSize = 25,
) -> Page[Customer]:
    principal.require(*MANAGERS)
    query = select(customers)
    if source_id is not None:
        query = query.where(customers.c.source_id == source_id)
    if active is not None:
        query = query.where(
            customers.c.archived_at.is_(None) if active else customers.c.archived_at.is_not(None)
        )
    async with request.app.state.database() as session:
        return await _page(
            session,
            query,
            customers.c,
            Customer,
            cursor=cursor,
            limit=limit,
            context=f"customers:{source_id}:{active}",
        )


@router.post("/customers", status_code=201)
async def create_customer(
    request: Request,
    principal: CurrentPrincipal,
    data: CustomerCreate,
    idempotency_key: IdempotencyKey,
) -> Customer:
    async def action(session: AsyncSession) -> Customer:
        if not await session.scalar(
            select(ingest_sources.c.id).where(
                ingest_sources.c.id == data.source_id,
                ingest_sources.c.active.is_(True),
            )
        ):
            raise ApiError(422, "invalid_source", "Active source required.")
        row = (
            (
                await session.execute(
                    insert(customers).values(**data.model_dump()).returning(customers)
                )
            )
            .mappings()
            .one()
        )
        return Customer.model_validate(row)

    return await _command(
        request,
        principal,
        "customer.created",
        Customer,
        action,
        key=idempotency_key,
        payload=data.model_dump(mode="json"),
    )


@router.get("/customers/{customer_id}")
async def get_customer(
    request: Request, principal: CurrentPrincipal, customer_id: UUID
) -> Customer:
    principal.require(*MANAGERS)
    async with request.app.state.database() as session:
        row = (
            (
                await session.execute(
                    select(customers).where(
                        customers.c.id == customer_id,
                    )
                )
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise _not_found()
        return Customer.model_validate(row)


@router.patch("/customers/{customer_id}")
async def change_customer(
    request: Request,
    principal: CurrentPrincipal,
    customer_id: UUID,
    data: CustomerChange,
) -> Customer:
    async def action(session: AsyncSession) -> Customer:
        query = select(customers).where(customers.c.id == customer_id).with_for_update()
        old = (await session.execute(query)).mappings().one_or_none()
        if old is None:
            raise _not_found()
        _check_version(old["version"], data.expected_version)
        values = data.model_dump(exclude={"expected_version", "archived"}, exclude_none=True)
        if data.archived is not None:
            values["archived_at"] = (
                old["archived_at"] or datetime.now(UTC) if data.archived else None
            )
        row = (
            (
                await session.execute(
                    update(customers)
                    .where(customers.c.id == customer_id)
                    .values(
                        **values,
                        version=old["version"] + 1,
                        updated_at=func.now(),
                    )
                    .returning(customers)
                )
            )
            .mappings()
            .one()
        )
        return Customer.model_validate(row)

    return await _command(request, principal, "customer.updated", Customer, action)


def _department_query(principal: CurrentPrincipal) -> Select[Any]:
    query = select(departments)
    if principal.roles.isdisjoint(MANAGERS):
        principal.require("department_manager", "department_employee")
        query = query.where(departments.c.id.in_(principal.departments))
    return query


@router.get("/departments")
async def list_departments(
    request: Request,
    principal: CurrentPrincipal,
    active: bool | None = None,
    cursor: str | None = None,
    limit: PageSize = 25,
) -> Page[Department]:
    query = _department_query(principal)
    if active is not None:
        query = query.where(departments.c.active.is_(active))
    async with request.app.state.database() as session:
        return await _page(
            session,
            query,
            departments.c,
            Department,
            cursor=cursor,
            limit=limit,
            context=f"departments:{principal.id}:{active}",
        )


@router.post("/departments", status_code=201)
async def create_department(
    request: Request,
    principal: CurrentPrincipal,
    data: DepartmentCreate,
    idempotency_key: IdempotencyKey,
) -> Department:
    if data.code in {"other", "no_complaint", "insufficient_information", "unknown"}:
        raise ApiError(422, "invalid_department", "Department code is reserved.")

    async def action(session: AsyncSession) -> Department:
        row = (
            (
                await session.execute(
                    insert(departments).values(**data.model_dump()).returning(departments)
                )
            )
            .mappings()
            .one()
        )
        return Department.model_validate(row)

    return await _command(
        request,
        principal,
        "department.created",
        Department,
        action,
        key=idempotency_key,
        payload=data.model_dump(mode="json"),
    )


@router.get("/departments/{department_id}")
async def get_department(
    request: Request,
    principal: CurrentPrincipal,
    department_id: UUID,
) -> Department:
    query = _department_query(principal).where(departments.c.id == department_id)
    async with request.app.state.database() as session:
        row = (await session.execute(query)).mappings().one_or_none()
        if row is None:
            raise _not_found()
        return Department.model_validate(row)


@router.patch("/departments/{department_id}")
async def change_department(
    request: Request,
    principal: CurrentPrincipal,
    department_id: UUID,
    data: DepartmentChange,
) -> Department:
    async def action(session: AsyncSession) -> Department:
        query = (
            select(departments.c.version).where(departments.c.id == department_id).with_for_update()
        )
        version = await session.scalar(query)
        if version is None:
            raise _not_found()
        _check_version(version, data.expected_version)
        row = (
            (
                await session.execute(
                    update(departments)
                    .where(
                        departments.c.id == department_id,
                    )
                    .values(
                        **data.model_dump(exclude={"expected_version"}, exclude_none=True),
                        version=version + 1,
                        updated_at=func.now(),
                    )
                    .returning(departments)
                )
            )
            .mappings()
            .one()
        )
        return Department.model_validate(row)

    return await _command(request, principal, "department.updated", Department, action)


def _policy_query() -> Select[Any]:
    return select(
        routing_policies,
        func.coalesce(policy_activation.c.policy_id == routing_policies.c.id, False).label(
            "active"
        ),
    ).select_from(
        routing_policies.outerjoin(
            policy_activation,
            policy_activation.c.policy_id == routing_policies.c.id,
        )
    )


def policy_department_query() -> Select[Any]:
    return (
        select(
            departments.c.id,
            departments.c.code,
            departments.c.name,
            departments.c.description,
            departments.c.responsibilities,
            departments.c.routing_instructions,
        )
        .where(departments.c.active.is_(True))
        .order_by(departments.c.code)
    )


@router.get("/routing-policies")
async def list_policies(
    request: Request,
    principal: CurrentPrincipal,
    cursor: str | None = None,
    limit: PageSize = 25,
) -> Page[Policy]:
    principal.require(*MANAGERS)
    async with request.app.state.database() as session:
        return await _page(
            session,
            _policy_query(),
            routing_policies.c,
            Policy,
            cursor=cursor,
            limit=limit,
            context="routing-policies",
        )


@router.get("/routing-policies/{policy_id}")
async def get_policy(request: Request, principal: CurrentPrincipal, policy_id: UUID) -> Policy:
    principal.require(*MANAGERS)
    async with request.app.state.database() as session:
        row = (
            (
                await session.execute(
                    _policy_query().where(
                        routing_policies.c.id == policy_id,
                    )
                )
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise _not_found()
        return Policy.model_validate(row)


@router.post("/routing-policies", status_code=201)
async def create_policy(
    request: Request,
    principal: CurrentPrincipal,
    data: PolicyCreate,
    idempotency_key: IdempotencyKey,
) -> Policy:
    codes = sorted(data.department_codes)

    async def action(session: AsyncSession) -> Policy:
        definitions = (
            (
                await session.execute(
                    policy_department_query().where(
                        departments.c.code.in_(codes),
                    )
                )
            )
            .mappings()
            .all()
        )
        if len(definitions) != len(codes):
            raise ApiError(422, "inactive_department", "Policies require active departments.")
        revision = await session.scalar(
            select(func.coalesce(func.max(routing_policies.c.revision), 0) + 1)
        )
        snapshot = {
            "name": data.name,
            "threshold": data.threshold,
            "departments": [dict(row, id=str(row["id"])) for row in definitions],
        }
        row = (
            (
                await session.execute(
                    insert(routing_policies)
                    .values(
                        revision=revision,
                        snapshot=snapshot,
                        created_by=principal.id,
                    )
                    .returning(routing_policies)
                )
            )
            .mappings()
            .one()
        )
        return Policy.model_validate(dict(row, active=False))

    return await _command(
        request,
        principal,
        "policy.created",
        Policy,
        action,
        key=idempotency_key,
        payload={"name": data.name, "threshold": data.threshold, "department_codes": codes},
    )


@router.post("/routing-policies/{policy_id}/activate")
async def activate_policy(
    request: Request,
    principal: CurrentPrincipal,
    policy_id: UUID,
    idempotency_key: IdempotencyKey,
) -> Policy:
    async def action(session: AsyncSession) -> Policy:
        record = (
            (
                await session.execute(
                    _policy_query().where(
                        routing_policies.c.id == policy_id,
                    )
                )
            )
            .mappings()
            .one_or_none()
        )
        if record is None:
            raise _not_found()
        ids = [UUID(department["id"]) for department in record["snapshot"]["departments"]]
        active = (
            await session.scalars(
                select(departments.c.id).where(
                    departments.c.active.is_(True),
                    departments.c.id.in_(ids),
                )
            )
        ).all()
        if len(active) != len(ids):
            raise ApiError(409, "inactive_department", "Policy references inactive departments.")
        await session.execute(
            pg_insert(policy_activation)
            .values(
                singleton=True,
                policy_id=policy_id,
                activated_by=principal.id,
            )
            .on_conflict_do_update(
                index_elements=[policy_activation.c.singleton],
                set_={
                    "policy_id": policy_id,
                    "activated_by": principal.id,
                    "activated_at": func.now(),
                },
            )
        )
        return Policy.model_validate(dict(record, active=True))

    return await _command(
        request,
        principal,
        "policy.activated",
        Policy,
        action,
        key=idempotency_key,
        payload={"policy_id": str(policy_id)},
    )
