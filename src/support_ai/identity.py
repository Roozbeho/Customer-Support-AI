"""Versioned identity projections and administrative lifecycle."""

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Request
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import delete, func, insert, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from support_ai.auth import ROLES, CurrentPrincipal, load_principal
from support_ai.errors import ApiError
from support_ai.persistence.schema_v1 import (
    audit_logs,
    idempotency_keys,
    source_grants,
    user_departments,
    user_roles,
    users,
)

router = APIRouter(prefix="/api/v1/users", tags=["identity"])
IdempotencyKey = Annotated[str, Header(min_length=1, max_length=128, pattern=r"^[!-~]+$")]


class UserPermissions(BaseModel):
    roles: set[str] = Field(max_length=8)
    departments: set[UUID] = Field(default_factory=set, max_length=100)
    sources: set[UUID] = Field(default_factory=set, max_length=100)
    active: bool = True


class EnrollUser(UserPermissions):
    access_token: SecretStr = Field(min_length=1, max_length=8192)
    display_name: str | None = Field(default=None, max_length=240)


class ChangeUser(UserPermissions):
    expected_version: int = Field(ge=1)
    display_name: str | None = Field(default=None, max_length=240)


class UserAccess(BaseModel):
    id: UUID
    roles: list[str]
    departments: list[UUID]
    sources: list[UUID]


class UserRecord(UserAccess):
    issuer: str
    subject: str
    active: bool
    version: int
    display_name: str | None


async def _record(session: AsyncSession, user_id: UUID) -> UserRecord:
    record = (await session.execute(select(users).where(users.c.id == user_id))).one_or_none()
    if record is None:
        raise ApiError(404, "not_found", "User not found.")
    return UserRecord(
        **dict(record._mapping),
        roles=sorted(
            await session.scalars(
                select(user_roles.c.role_code).where(user_roles.c.user_id == user_id)
            )
        ),
        departments=sorted(
            await session.scalars(
                select(user_departments.c.department_id).where(
                    user_departments.c.user_id == user_id
                )
            )
        ),
        sources=sorted(
            await session.scalars(
                select(source_grants.c.source_id).where(source_grants.c.user_id == user_id)
            )
        ),
    )


async def _replace_permissions(
    session: AsyncSession, user_id: UUID, permissions: UserPermissions
) -> None:
    for table, name, values in (
        (user_roles, "role_code", permissions.roles),
        (user_departments, "department_id", permissions.departments),
        (source_grants, "source_id", permissions.sources),
    ):
        await session.execute(delete(table).where(table.c.user_id == user_id))
        if values:
            await session.execute(
                insert(table), [{"user_id": user_id, name: item} for item in values]
            )


def _validate(permissions: UserPermissions, *, service: bool) -> None:
    if not permissions.roles <= ROLES:
        raise ApiError(422, "invalid_roles", "One or more roles are invalid.")
    if (service and permissions.roles != {"integration_service"}) or (
        not service and "integration_service" in permissions.roles
    ):
        raise ApiError(422, "invalid_roles", "Roles must match the verified client type.")


async def _audit(
    session: AsyncSession, request: Request, actor: UUID, user: UUID, action: str
) -> None:
    await session.execute(
        insert(audit_logs).values(
            actor_id=actor,
            resource_id=user,
            resource_type="user",
            action=action,
            correlation_id=request.state.request_id,
        )
    )


@router.get("/me")
async def me(principal: CurrentPrincipal) -> UserAccess:
    return UserAccess(
        id=principal.id,
        roles=sorted(principal.roles),
        departments=sorted(principal.departments),
        sources=sorted(principal.sources),
    )


@router.get("")
async def list_users(
    request: Request,
    principal: CurrentPrincipal,
    after: UUID | None = None,
) -> list[UserRecord]:
    principal.require("super_admin")
    async with request.app.state.database() as session:
        query = select(users.c.id).order_by(users.c.id).limit(25)
        if after is not None:
            query = query.where(users.c.id > after)
        ids = await session.scalars(query)
        return [await _record(session, user_id) for user_id in ids]


@router.get("/{user_id}")
async def get_user(request: Request, principal: CurrentPrincipal, user_id: UUID) -> UserRecord:
    principal.require("super_admin")
    async with request.app.state.database() as session:
        return await _record(session, user_id)


@router.post("", status_code=201)
async def enroll_user(
    request: Request,
    principal: CurrentPrincipal,
    command: EnrollUser,
    idempotency_key: IdempotencyKey,
) -> UserRecord:
    principal.require("super_admin")
    identity = await request.app.state.oidc.verify(command.access_token.get_secret_value())
    service = identity.client_id in request.app.state.settings.oidc_service_clients
    _validate(command, service=service)
    fingerprint = hashlib.sha256(
        repr(
            (
                identity,
                command.display_name,
                command.active,
                sorted(command.roles),
                sorted(command.departments),
                sorted(command.sources),
            )
        ).encode()
    ).hexdigest()
    try:
        async with request.app.state.database.begin() as session:
            await session.execute(text("SELECT pg_advisory_xact_lock(481353, 2)"))
            current = await load_principal(session, principal.identity)
            current.require("super_admin")
            scope = (
                idempotency_keys.c.principal_id == current.id,
                idempotency_keys.c.operation == "enroll_user",
                idempotency_keys.c.key == idempotency_key,
            )
            replay = (await session.execute(select(idempotency_keys).where(*scope))).one_or_none()
            if replay is not None and replay.expires_at > datetime.now(UTC):
                if replay.fingerprint != fingerprint:
                    raise ApiError(409, "idempotency_conflict", "Idempotency key conflicts.")
                return UserRecord.model_validate(replay.result)
            if replay is not None:
                await session.execute(delete(idempotency_keys).where(*scope))
            user_id = await session.scalar(
                insert(users)
                .values(
                    issuer=identity.issuer,
                    subject=identity.subject,
                    client_id=identity.client_id,
                    active=command.active,
                    display_name=command.display_name,
                )
                .returning(users.c.id)
            )
            await _replace_permissions(session, user_id, command)
            result = await _record(session, user_id)
            await session.execute(
                insert(idempotency_keys).values(
                    principal_id=current.id,
                    operation="enroll_user",
                    key=idempotency_key,
                    fingerprint=fingerprint,
                    fingerprint_version=1,
                    result=result.model_dump(mode="json"),
                    expires_at=datetime.now(UTC) + timedelta(hours=24),
                )
            )
            await _audit(session, request, current.id, user_id, "user_enrolled")
            return result
    except IntegrityError:
        raise ApiError(409, "user_conflict", "User or permission conflicts.") from None


@router.patch("/{user_id}")
async def change_user(
    request: Request,
    principal: CurrentPrincipal,
    user_id: UUID,
    command: ChangeUser,
) -> UserRecord:
    principal.require("super_admin")
    try:
        async with request.app.state.database.begin() as session:
            await session.execute(text("SELECT pg_advisory_xact_lock(481353, 2)"))
            current = await load_principal(session, principal.identity)
            current.require("super_admin")
            before = await _record(session, user_id)
            client_id = await session.scalar(select(users.c.client_id).where(users.c.id == user_id))
            _validate(command, service=client_id in request.app.state.settings.oidc_service_clients)
            if before.version != command.expected_version:
                raise ApiError(409, "version_conflict", "User was changed.")
            if (
                before.active
                and "super_admin" in before.roles
                and (not command.active or "super_admin" not in command.roles)
            ):
                count = await session.scalar(
                    select(func.count())
                    .select_from(users.join(user_roles, users.c.id == user_roles.c.user_id))
                    .where(users.c.active.is_(True), user_roles.c.role_code == "super_admin")
                )
                if count == 1:
                    raise ApiError(
                        409, "last_administrator", "At least one administrator is required."
                    )
            await session.execute(
                update(users)
                .where(users.c.id == user_id)
                .values(
                    active=command.active,
                    display_name=command.display_name,
                    version=before.version + 1,
                )
            )
            await _replace_permissions(session, user_id, command)
            await _audit(session, request, current.id, user_id, "user_updated")
            return await _record(session, user_id)
    except IntegrityError:
        raise ApiError(409, "user_conflict", "User or permission conflicts.") from None
