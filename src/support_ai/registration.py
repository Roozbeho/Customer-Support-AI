"""Authenticated audio registration with PostgreSQL-owned idempotency."""

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC
from typing import Annotated, Literal
from uuid import UUID, uuid4

import anyio
from fastapi import APIRouter, Query, Request, Response
from pydantic import AwareDatetime, BaseModel, Field, ValidationError
from redis.exceptions import RedisError
from sqlalchemy import exists, func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from support_ai.auth import CurrentPrincipal, Principal, forbidden, load_principal
from support_ai.catalog import MANUAL_SOURCE
from support_ai.errors import ADMISSION_ERRORS, COMMAND_ERRORS, ApiError, ErrorResponse
from support_ai.identity import IdempotencyKey
from support_ai.media import AudioMedia, ParsedUpload, inspect_audio, parse_upload
from support_ai.persistence.schema_v1 import (
    audio_files,
    audit_logs,
    calls,
    capacity_slots,
    customers,
    idempotency_keys,
    ingest_sources,
    policy_activation,
    processing_jobs,
    upload_attempts,
)
from support_ai.persistence.storage import (
    ObjectMetadata,
    ObjectStorage,
    StorageError,
    verify_object,
)
from support_ai.runs import start_run
from support_ai.storage_ops import Attempt

router = APIRouter(prefix="/api/v1/calls", tags=["registration"])
_RATE_LIMIT = """
local current = redis.call('INCR', KEYS[1])
if current == 1 then redis.call('EXPIRE', KEYS[1], 60) end
return current
"""
_ACTIVE_JOB = ("QUEUED", "PROCESSING")
_CLIENT_REFERENCE = r"^ui-[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$"
ClientReference = Annotated[str, Query(pattern=_CLIENT_REFERENCE)]
_ABANDONMENT = "call.register.abandon"


class RegistrationInput(BaseModel):
    recorded_at: AwareDatetime
    external_call_id: Annotated[str, Field(min_length=1, max_length=128)] | None = None
    customer_id: UUID | None = None
    scenario: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{1,63}$")] = "single_logistics"


class Registration(BaseModel):
    call_id: UUID
    job_id: UUID
    status: Literal["queued"] = "queued"
    message: str = "Recording accepted for asynchronous processing."


class RegistrationAccepted(BaseModel):
    status: Literal["accepted"]
    registration: Registration


class RegistrationInProgress(BaseModel):
    status: Literal["in_progress"]
    retry_after_seconds: int


class RegistrationRetryable(BaseModel):
    status: Literal["retryable"]


class RegistrationAbandoned(BaseModel):
    status: Literal["abandoned"]


RegistrationStatus = Annotated[
    RegistrationAccepted | RegistrationInProgress | RegistrationRetryable | RegistrationAbandoned,
    Field(discriminator="status"),
]


@dataclass(frozen=True, slots=True)
class Reserved:
    attempt: Attempt
    policy: UUID
    fingerprint: str


def _registration_conflict() -> ApiError:
    return ApiError(
        409, "idempotency_conflict", "Registration identity already has different input."
    )


def _busy() -> ApiError:
    return ApiError(
        409,
        "registration_in_progress",
        "Equivalent registration is in progress.",
        headers={"Retry-After": "2"},
    )


def _unavailable() -> ApiError:
    return ApiError(503, "storage_unavailable", "Recording storage is unavailable.")


async def _abandoned(session: AsyncSession, actor: UUID, client_reference: str) -> bool:
    return bool(
        await session.scalar(
            select(idempotency_keys.c.id).where(
                idempotency_keys.c.principal_id == actor,
                idempotency_keys.c.operation == _ABANDONMENT,
                idempotency_keys.c.key == client_reference,
            )
        )
    )


def _source(principal: Principal) -> UUID:
    if principal.roles & {"support_manager", "super_admin"}:
        return MANUAL_SOURCE
    if "integration_service" in principal.roles and len(principal.sources) == 1:
        return next(iter(principal.sources))
    raise forbidden()


def _inspect(upload: ParsedUpload, seconds: int) -> tuple[AudioMedia, ObjectMetadata]:
    media = inspect_audio(upload.stream, upload.filename, upload.content_type, seconds)
    digest = hashlib.sha256()
    while chunk := upload.stream.read(65536):
        digest.update(chunk)
    upload.stream.seek(0)
    return media, ObjectMetadata(upload.size, media.content_type, digest.hexdigest())


async def _reserve(
    request: Request,
    actor: Principal,
    source: UUID,
    key: str,
    data: RegistrationInput,
    media: AudioMedia,
    fingerprint: str,
) -> Reserved | Registration:
    config = request.app.state.settings
    async with request.app.state.database.begin() as session:
        await session.execute(select(capacity_slots.c.singleton).with_for_update())
        current = await load_principal(session, actor.identity)
        if _source(current) != source:
            raise forbidden()
        if source == MANUAL_SOURCE:
            for reference in {data.external_call_id, f"ui-{key}"}:
                if (
                    reference
                    and re.fullmatch(_CLIENT_REFERENCE, reference)
                    and await _abandoned(session, current.id, reference)
                ):
                    raise ApiError(409, "registration_abandoned", "Registration was abandoned.")
        now = (await session.execute(select(func.clock_timestamp()))).scalar_one()
        if not await session.scalar(
            select(ingest_sources.c.id).where(
                ingest_sources.c.id == source,
                ingest_sources.c.active.is_(True),
            )
        ):
            raise forbidden()
        key_match = (
            await session.execute(
                select(idempotency_keys).where(
                    idempotency_keys.c.principal_id == current.id,
                    idempotency_keys.c.operation == "call.register",
                    idempotency_keys.c.key == key,
                )
            )
        ).one_or_none()
        external = (
            None
            if data.external_call_id is None
            else await session.scalar(
                select(calls.c.id).where(
                    calls.c.source_id == source,
                    calls.c.external_call_id == data.external_call_id,
                )
            )
        )
        if key_match is not None:
            if key_match.fingerprint != fingerprint:
                raise _registration_conflict()
            if external is not None and external != key_match.call_id:
                raise _registration_conflict()
        canonical = key_match.call_id if key_match is not None else external
        if canonical is not None:
            associated = (
                await session.execute(
                    select(calls)
                    .where(
                        calls.c.id == canonical,
                        calls.c.source_id == source,
                    )
                    .with_for_update()
                )
            ).one_or_none()
            if associated is None:
                raise forbidden()
            binding = (
                await session.execute(
                    select(idempotency_keys)
                    .where(
                        idempotency_keys.c.operation == "call.register",
                        idempotency_keys.c.call_id == canonical,
                    )
                    .order_by(idempotency_keys.c.created_at)
                    .limit(1)
                )
            ).one_or_none()
            if binding is None or binding.fingerprint != fingerprint:
                raise _registration_conflict()
            if binding.result is not None:
                if key_match is None:
                    await session.execute(
                        insert(idempotency_keys).values(
                            principal_id=current.id,
                            operation="call.register",
                            key=key,
                            fingerprint=fingerprint,
                            fingerprint_version=1,
                            call_id=canonical,
                            result=binding.result,
                        )
                    )
                return Registration.model_validate(binding.result)
            active = await session.scalar(
                select(upload_attempts.c.id)
                .where(
                    upload_attempts.c.call_id == canonical,
                    upload_attempts.c.state == "RESERVED",
                    upload_attempts.c.lease_expires_at > now,
                )
                .limit(1)
            )
            if active is not None:
                raise _busy()
        pending = await session.scalar(
            select(func.count())
            .select_from(upload_attempts)
            .where(
                upload_attempts.c.state == "RESERVED",
                upload_attempts.c.lease_expires_at > now,
            )
        )
        jobs = await session.scalar(
            select(func.count())
            .select_from(processing_jobs)
            .where(
                processing_jobs.c.state.in_(_ACTIVE_JOB),
            )
        )
        if pending + jobs >= config.pending_work_cap:
            raise ApiError(
                503,
                "capacity_exhausted",
                "Registration capacity is exhausted.",
                headers={"Retry-After": "2"},
            )
        policy = await session.scalar(select(policy_activation.c.policy_id))
        if policy is None:
            raise ApiError(503, "policy_unavailable", "No routing policy is configured.")
        if (
            canonical is None
            and data.customer_id is not None
            and not await session.scalar(
                select(customers.c.id).where(
                    customers.c.id == data.customer_id,
                    customers.c.source_id == source,
                    customers.c.archived_at.is_(None),
                )
            )
        ):
            raise ApiError(422, "invalid_customer", "Customer is unavailable in this source.")
        if canonical is None:
            canonical = uuid4()
            await session.execute(
                insert(calls).values(
                    id=canonical,
                    owner_id=current.id,
                    source_id=source,
                    customer_id=data.customer_id,
                    external_call_id=data.external_call_id,
                    recorded_at=data.recorded_at,
                    scenario=data.scenario,
                )
            )
        if key_match is None:
            await session.execute(
                insert(idempotency_keys).values(
                    principal_id=current.id,
                    operation="call.register",
                    key=key,
                    fingerprint=fingerprint,
                    fingerprint_version=1,
                    call_id=canonical,
                )
            )
        attempt = Attempt.create(canonical, config.storage_bucket, media.extension, now)
        await session.execute(attempt.reservation(now))
        return Reserved(attempt, policy, fingerprint)


async def _finish(
    request: Request,
    actor: Principal,
    source: UUID,
    reserved: Reserved,
    upload: ParsedUpload,
    media: AudioMedia,
    expected: ObjectMetadata,
) -> Registration:
    async with request.app.state.database.begin() as session:
        await session.execute(select(capacity_slots.c.singleton).with_for_update())
        current = await load_principal(session, actor.identity)
        if _source(current) != source:
            raise forbidden()
        attempt = reserved.attempt
        await session.execute(
            select(calls.c.id)
            .where(
                calls.c.id == attempt.call_id,
                calls.c.registered_at.is_(None),
            )
            .with_for_update()
        )
        row = (
            await session.execute(
                select(upload_attempts)
                .where(
                    upload_attempts.c.id == attempt.id,
                )
                .with_for_update()
            )
        ).one()
        now = (await session.execute(select(func.clock_timestamp()))).scalar_one()
        if (
            row.state != "RESERVED"
            or row.lease_token != attempt.token
            or row.lease_expires_at <= now
        ):
            raise _busy()
        recording = uuid4()
        await session.execute(
            insert(audio_files).values(
                id=recording,
                call_id=attempt.call_id,
                attempt_id=attempt.id,
                original_name=upload.filename,
                mime_type=media.content_type,
                container=media.container,
                codec=media.codec,
                byte_count=expected.size,
                duration_ms=media.duration_ms,
                sample_rate=media.sample_rate,
                channels=media.channels,
                sha256=expected.sha256,
            )
        )
        await session.execute(
            update(upload_attempts)
            .where(
                upload_attempts.c.id == attempt.id,
            )
            .values(state="FINALIZED")
        )
        await session.execute(
            update(calls)
            .where(calls.c.id == attempt.call_id)
            .values(
                registered_at=now,
            )
        )
        job = await session.run_sync(
            start_run,
            call_id=attempt.call_id,
            audio_id=recording,
            audio_sha256=expected.sha256,
            policy_id=reserved.policy,
            correlation_id=request.state.request_id,
            now=now,
            mock=request.app.state.settings.mock_providers,
            gapgpt_customer_export=request.app.state.settings.gapgpt_customer_export,
        )
        response = Registration(call_id=attempt.call_id, job_id=job)
        await session.execute(
            update(idempotency_keys)
            .where(
                idempotency_keys.c.operation == "call.register",
                idempotency_keys.c.call_id == attempt.call_id,
                idempotency_keys.c.fingerprint == reserved.fingerprint,
            )
            .values(result=response.model_dump(mode="json"))
        )
        await session.execute(
            insert(audit_logs).values(
                actor_id=current.id,
                action="call.registered",
                resource_type="call",
                resource_id=attempt.call_id,
                correlation_id=request.state.request_id,
            )
        )
        return response


async def _admit(request: Request, actor: UUID) -> None:
    config = request.app.state.settings
    try:
        hits = await request.app.state.cache.eval(
            _RATE_LIMIT, 1, f"{config.redis_namespace}:upload:{actor}"
        )
    except RedisError:
        raise ApiError(
            503, "admission_unavailable", "Upload admission is temporarily unavailable."
        ) from None
    if hits > 60:
        raise ApiError(
            429, "rate_limited", "Upload rate limit exceeded.", headers={"Retry-After": "60"}
        )


@router.post(
    "",
    status_code=202,
    responses={
        **COMMAND_ERRORS,
        **ADMISSION_ERRORS,
        409: {"model": ErrorResponse, "headers": ADMISSION_ERRORS[429]["headers"]},
        413: {"model": ErrorResponse},
        503: {"model": ErrorResponse, "headers": ADMISSION_ERRORS[429]["headers"]},
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["audio", "recorded_at"],
                        "properties": {
                            "audio": {"type": "string", "format": "binary"},
                            "recorded_at": {"type": "string", "format": "date-time"},
                            "external_call_id": {"type": "string"},
                            "customer_id": {"type": "string", "format": "uuid"},
                            "scenario": {"type": "string"},
                        },
                    }
                },
            },
        }
    },
)
async def register(
    request: Request,
    response: Response,
    principal: CurrentPrincipal,
    idempotency_key: IdempotencyKey,
) -> Registration:
    source = _source(principal)
    config = request.app.state.settings
    await _admit(request, principal.id)
    storage: ObjectStorage | None = request.app.state.storage_uploader
    if storage is None:
        raise _unavailable()
    slots = request.app.state.upload_slots
    try:
        slots.acquire_nowait()
    except anyio.WouldBlock:
        raise ApiError(
            503, "upload_busy", "All upload slots are occupied.", headers={"Retry-After": "2"}
        ) from None
    try:
        async with parse_upload(request, max_audio_bytes=config.max_audio_bytes) as payload:
            try:
                data = RegistrationInput.model_validate(payload.metadata)
            except ValidationError:
                raise ApiError(422, "invalid_input", "Recording metadata is invalid.") from None
            data.recorded_at = data.recorded_at.astimezone(UTC)
            media, expected = await anyio.to_thread.run_sync(
                _inspect, payload, config.max_audio_seconds
            )
            canonical = {
                "metadata": data.model_dump(mode="json"),
                "source": str(source),
                "name": payload.filename,
                "sha256": expected.sha256,
            }
            fingerprint = hashlib.sha256(json.dumps(canonical, sort_keys=True).encode()).hexdigest()
            reservation = await _reserve(
                request, principal, source, idempotency_key, data, media, fingerprint
            )
            if isinstance(reservation, Registration):
                result = reservation
            else:
                try:
                    await anyio.to_thread.run_sync(
                        storage.write, reservation.attempt.reference, payload.stream, expected
                    )
                    await anyio.to_thread.run_sync(
                        verify_object, storage, reservation.attempt.reference, expected
                    )
                except StorageError:
                    raise _unavailable() from None
                result = await _finish(
                    request, principal, source, reservation, payload, media, expected
                )
    finally:
        slots.release()
    response.headers["Location"] = f"/api/v1/calls/{result.call_id}/processing-status"
    return result


async def _registration_status(
    session: AsyncSession, actor: UUID, client_reference: str
) -> RegistrationStatus | None:
    if await _abandoned(session, actor, client_reference):
        return RegistrationAbandoned(status="abandoned")
    progress = exists(
        select(upload_attempts.c.id).where(
            upload_attempts.c.call_id == calls.c.id,
            upload_attempts.c.state == "RESERVED",
            upload_attempts.c.lease_expires_at > func.clock_timestamp(),
        )
    )
    row = (
        await session.execute(
            select(calls.c.registered_at, idempotency_keys.c.result, progress.label("active"))
            .join(idempotency_keys, idempotency_keys.c.call_id == calls.c.id)
            .where(
                calls.c.source_id == MANUAL_SOURCE,
                calls.c.external_call_id == client_reference,
                calls.c.owner_id == actor,
                idempotency_keys.c.principal_id == actor,
                idempotency_keys.c.key == client_reference.removeprefix("ui-"),
                idempotency_keys.c.operation == "call.register",
            )
        )
    ).one_or_none()
    if row is None:
        return None
    if row.registered_at is not None and row.result is not None:
        return RegistrationAccepted(
            status="accepted", registration=Registration.model_validate(row.result)
        )
    if row.active:
        return RegistrationInProgress(status="in_progress", retry_after_seconds=2)
    return RegistrationRetryable(status="retryable")


@router.get(
    "/registration-status",
    response_model_exclude_none=True,
    responses={404: {"model": ErrorResponse}},
)
async def registration_status(
    request: Request,
    response: Response,
    principal: CurrentPrincipal,
    client_reference: ClientReference,
) -> RegistrationStatus:
    principal.require("support_manager", "super_admin")
    async with request.app.state.database() as session:
        status = await _registration_status(session, principal.id, client_reference)
    if status is None:
        raise ApiError(404, "not_found", "Registration not found.")
    if isinstance(status, RegistrationInProgress):
        response.headers["Retry-After"] = str(status.retry_after_seconds)
    return status


@router.post(
    "/registration-status/abandon",
    response_model_exclude_none=True,
    responses=ADMISSION_ERRORS,
)
async def abandon_registration(
    request: Request,
    response: Response,
    principal: CurrentPrincipal,
    client_reference: ClientReference,
) -> RegistrationAccepted | RegistrationInProgress | RegistrationAbandoned:
    principal.require("support_manager", "super_admin")
    await _admit(request, principal.id)
    async with request.app.state.database.begin() as session:
        await session.execute(select(capacity_slots.c.singleton).with_for_update())
        current = await load_principal(session, principal.identity)
        current.require("support_manager", "super_admin")
        status = await _registration_status(session, current.id, client_reference)
        if isinstance(status, RegistrationInProgress):
            response.headers["Retry-After"] = str(status.retry_after_seconds)
            return status
        if isinstance(status, RegistrationAccepted | RegistrationAbandoned):
            return status
        await session.execute(
            insert(idempotency_keys).values(
                principal_id=current.id,
                operation=_ABANDONMENT,
                key=client_reference,
                fingerprint=hashlib.sha256(client_reference.encode()).hexdigest(),
                fingerprint_version=1,
            )
        )
        return RegistrationAbandoned(status="abandoned")


@router.get("/{call_id}/processing-status")
async def processing_status(
    request: Request,
    principal: CurrentPrincipal,
    call_id: UUID,
) -> dict[str, str]:
    predicates = [calls.c.id == call_id, calls.c.registered_at.is_not(None)]
    if not principal.full_recordings:
        predicates.append(calls.c.source_id == _source(principal))
    async with request.app.state.database() as session:
        row = (
            await session.execute(
                select(processing_jobs.c.id, processing_jobs.c.state)
                .join(calls, calls.c.id == processing_jobs.c.call_id)
                .where(*predicates)
                .order_by(processing_jobs.c.run_number.desc())
                .limit(1)
            )
        ).one_or_none()
    if row is None:
        raise ApiError(404, "not_found", "Registration not found.")
    return {"call_id": str(call_id), "job_id": str(row.id), "status": row.state.lower()}
