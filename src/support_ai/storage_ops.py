"""Fenced upload attempts, storage reconciliation and digest-preserving restoration."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import BinaryIO
from uuid import UUID, uuid4

from sqlalchemy import Connection, Engine, Insert, exists, func, insert, select, update
from sqlalchemy.sql.elements import ColumnElement

from support_ai.auth import forbidden
from support_ai.errors import ApiError
from support_ai.persistence.schema_v1 import (
    audio_files,
    audio_object_history,
    audit_logs,
    calls,
    upload_attempts,
    user_roles,
    users,
)
from support_ai.persistence.storage import (
    ObjectMetadata,
    ObjectReference,
    ObjectStorage,
    StorageError,
    verify_object,
)

_LEASE = timedelta(minutes=2)
_RECHECK = timedelta(hours=1)


@dataclass(frozen=True, slots=True)
class Attempt:
    id: UUID
    call_id: UUID
    reference: ObjectReference
    token: UUID

    @classmethod
    def create(cls, call_id: UUID, bucket: str, extension: str, now: datetime) -> "Attempt":
        if extension not in {"wav", "mp3", "ogg", "flac", "m4a"}:
            raise ValueError("Unsupported recording extension.")
        attempt = uuid4()
        key = f"calls/{now:%Y/%m/%d}/{call_id}/original/{attempt}.{extension}"
        return cls(attempt, call_id, ObjectReference(bucket, key), uuid4())

    def reservation(self, now: datetime) -> Insert:
        return insert(upload_attempts).values(
            id=self.id,
            call_id=self.call_id,
            bucket=self.reference.bucket,
            object_key=self.reference.key,
            lease_token=self.token,
            lease_expires_at=now + _LEASE,
            cleanup_after=now + _LEASE + _RECHECK,
            state="RESERVED",
        )


def _has_reference() -> ColumnElement[bool]:
    return exists(
        select(audio_files.c.id).where(audio_files.c.attempt_id == upload_attempts.c.id)
    ) | exists(
        select(audio_object_history.c.id).where(
            audio_object_history.c.attempt_id == upload_attempts.c.id
        )
    )


def reconcile_attempts(engine: Engine, storage: ObjectStorage, *, limit: int = 50) -> int:
    with engine.begin() as db:
        now = db.execute(select(func.clock_timestamp())).scalar_one()
        expiring = (
            select(upload_attempts.c.id)
            .where(
                upload_attempts.c.state == "RESERVED",
                upload_attempts.c.lease_expires_at <= now,
            )
            .order_by(upload_attempts.c.lease_expires_at)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        db.execute(
            update(upload_attempts)
            .where(upload_attempts.c.id.in_(expiring))
            .values(
                state="EXPIRED",
            )
        )
        expired = db.execute(
            select(
                upload_attempts.c.id,
                upload_attempts.c.bucket,
                upload_attempts.c.object_key,
            )
            .where(
                upload_attempts.c.state.in_(("EXPIRED", "DELETED")),
                upload_attempts.c.cleanup_after <= now,
                ~_has_reference(),
            )
            .order_by(upload_attempts.c.cleanup_after, upload_attempts.c.id)
            .limit(limit)
            .with_for_update(skip_locked=True)
        ).all()
        if expired:
            db.execute(
                update(upload_attempts)
                .where(
                    upload_attempts.c.id.in_([row.id for row in expired]),
                )
                .values(cleanup_after=now + _RECHECK)
            )
    count = 0
    for row in expired:
        try:
            storage.delete(ObjectReference(row.bucket, row.object_key))
        except StorageError as error:
            if error.code != "missing":
                continue
        with engine.begin() as db:
            db.execute(
                update(upload_attempts)
                .where(
                    upload_attempts.c.id == row.id,
                    upload_attempts.c.state.in_(("EXPIRED", "DELETED")),
                    ~_has_reference(),
                )
                .values(state="DELETED")
            )
        count += 1
    return count


def untracked_inventory(
    engine: Engine,
    storage: ObjectStorage,
    bucket: str,
    cursor: str | None = None,
    *,
    limit: int = 100,
) -> tuple[list[ObjectReference], str | None]:
    scan, next_cursor = storage.inventory(bucket, "calls/", cursor, limit=limit)
    with engine.connect() as db:
        known = set(
            db.scalars(
                select(upload_attempts.c.object_key).where(
                    upload_attempts.c.bucket == bucket,
                    upload_attempts.c.object_key.in_([item.key for item in scan]),
                )
            )
        )
    return [item for item in scan if item.key not in known], next_cursor


def probe_original(engine: Engine, storage: ObjectStorage, recording: UUID) -> str:
    with engine.connect() as db:
        audio = db.execute(
            select(
                audio_files.c.id,
                audio_files.c.generation,
                audio_files.c.attempt_id,
                audio_files.c.byte_count,
                audio_files.c.mime_type,
                audio_files.c.sha256,
                upload_attempts.c.bucket,
                upload_attempts.c.object_key,
            )
            .join(upload_attempts, upload_attempts.c.id == audio_files.c.attempt_id)
            .where(audio_files.c.id == recording)
        ).one()
    expected = ObjectMetadata(audio.byte_count, audio.mime_type, audio.sha256)
    reference = ObjectReference(audio.bucket, audio.object_key)
    observed: list[str] = []
    for _ in range(2):
        try:
            verify_object(storage, reference, expected)
        except StorageError as error:
            if error.code not in ("missing", "corrupt"):
                raise
            observed.append(error.code.upper())
        else:
            return "AVAILABLE"
    if len(set(observed)) != 1:
        raise StorageError("unavailable")
    availability = observed[0]
    with engine.begin() as db:
        changed = db.execute(
            update(audio_files)
            .where(
                audio_files.c.id == recording,
                audio_files.c.generation == audio.generation,
                audio_files.c.attempt_id == audio.attempt_id,
            )
            .values(availability=availability)
        )
        if changed.rowcount != 1:
            return "STALE"
    return availability


def _require_operator(db: Connection, actor_id: UUID) -> None:
    if not db.scalar(
        select(users.c.id)
        .join(
            user_roles,
            user_roles.c.user_id == users.c.id,
        )
        .where(
            users.c.id == actor_id,
            users.c.active.is_(True),
            user_roles.c.role_code == "super_admin",
        )
        .with_for_update(of=users)
    ):
        raise forbidden()


def restore_original(
    engine: Engine,
    storage: ObjectStorage,
    recording: UUID,
    actor_id: UUID,
    stream: BinaryIO,
    *,
    expected_generation: int,
    reason: str,
) -> ObjectReference:
    if not reason.strip() or len(reason) > 512:
        raise ApiError(422, "invalid_reason", "A bounded restoration reason is required.")
    with engine.begin() as db:
        _require_operator(db, actor_id)
        audio = (
            db.execute(
                select(
                    audio_files,
                    upload_attempts.c.bucket,
                    upload_attempts.c.object_key,
                )
                .join(upload_attempts, upload_attempts.c.id == audio_files.c.attempt_id)
                .where(audio_files.c.id == recording)
            )
            .mappings()
            .one()
        )
        if audio["generation"] != expected_generation or audio["availability"] == "AVAILABLE":
            raise ApiError(
                409, "restore_conflict", "Recording does not match the restoration request."
            )
        now = db.execute(select(func.clock_timestamp())).scalar_one()
        extension = audio["object_key"].rsplit(".", 1)[-1]
        attempt = Attempt.create(audio["call_id"], audio["bucket"], extension, now)
        db.execute(attempt.reservation(now))
    expected = ObjectMetadata(audio["byte_count"], audio["mime_type"], audio["sha256"])
    storage.write(attempt.reference, stream, expected)
    verify_object(storage, attempt.reference, expected)
    with engine.begin() as db:
        _require_operator(db, actor_id)
        db.execute(select(calls.c.id).where(calls.c.id == attempt.call_id).with_for_update())
        current = (
            db.execute(
                select(audio_files)
                .where(
                    audio_files.c.id == recording,
                )
                .with_for_update()
            )
            .mappings()
            .one()
        )
        stored_attempt = (
            db.execute(
                select(upload_attempts)
                .where(
                    upload_attempts.c.id == attempt.id,
                )
                .with_for_update()
            )
            .mappings()
            .one()
        )
        now = db.execute(select(func.clock_timestamp())).scalar_one()
        if (
            current["generation"] != expected_generation
            or current["availability"] == "AVAILABLE"
            or stored_attempt["state"] != "RESERVED"
            or stored_attempt["lease_token"] != attempt.token
            or stored_attempt["lease_expires_at"] <= now
        ):
            raise ApiError(
                409, "restore_conflict", "Recording does not match the restoration request."
            )
        db.execute(
            insert(audio_object_history).values(
                audio_id=recording,
                attempt_id=current["attempt_id"],
                generation=expected_generation,
            )
        )
        db.execute(
            update(audio_files)
            .where(audio_files.c.id == recording)
            .values(
                attempt_id=attempt.id,
                generation=expected_generation + 1,
                availability="AVAILABLE",
            )
        )
        db.execute(
            update(upload_attempts)
            .where(upload_attempts.c.id == attempt.id)
            .values(
                state="FINALIZED",
            )
        )
        db.execute(
            insert(audit_logs).values(
                actor_id=actor_id,
                action="audio.restored",
                resource_type="audio",
                resource_id=recording,
                details={"reason": reason, "generation": expected_generation + 1},
            )
        )
    return attempt.reference
