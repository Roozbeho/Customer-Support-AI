"""Append-only paid dispatch records and the separate host synthetic budget."""

from __future__ import annotations

import fcntl
import json
import os
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from sqlalchemy import Connection, Engine, insert, select

from support_ai.gapgpt import (
    MAX_CUSTOMER_WINDOWS,
    MAX_WINDOWS,
    MODEL,
    PROMPT_VERSION,
    GatewayError,
    Projected,
    ResponseDiagnostics,
)
from support_ai.persistence.schema_v1 import (
    processing_artifacts,
    processing_jobs,
    processing_stages,
)
from support_ai.runs import CUSTOMER_REAL_BINDINGS
from support_ai.workflow import ACTIVE, Lease, _time

MAX_LIVE_ATTEMPTS = 23
MAX_LEDGER_BYTES = 16_384
# Approved independently of the launcher and the operator-selected path.
APPROVED_SYNTHETIC_SHA256 = "9e004d3cfe0fa3e100f8204ffe53e57aa44361596a9a00816cb3b67f68d91290"


@dataclass(frozen=True)
class LiveGate:
    isolated: bool
    enabled: bool
    fixture_sha256: str | None

    def allows(self, audio_sha256: str) -> bool:
        return (
            self.isolated
            and self.enabled
            and audio_sha256 == self.fixture_sha256 == APPROVED_SYNTHETIC_SHA256
        )


class Ledger:
    """Fixed host path shared across test stack lifetimes and launcher modes."""

    def __init__(self, path: Path) -> None:
        self.path = path

    @contextmanager
    def _open(self) -> Iterator[Any]:
        fd = os.open(self.path, os.O_RDWR | os.O_APPEND | os.O_NOFOLLOW | os.O_CLOEXEC)
        with os.fdopen(fd, "a+", encoding="utf-8") as journal:
            file = os.fstat(journal.fileno())
            if not stat.S_ISREG(file.st_mode) or file.st_mode & 0o007:
                raise GatewayError("gapgpt_unsafe_ledger")
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield journal

    @staticmethod
    def _entries(journal: Any) -> tuple[list[dict[str, Any]], set[int]]:
        journal.seek(0)
        raw = journal.read(MAX_LEDGER_BYTES + 1)
        if len(raw) > MAX_LEDGER_BYTES or (raw and not raw.endswith("\n")):
            raise GatewayError("gapgpt_corrupt_ledger")
        attempts: list[dict[str, Any]] = []
        settled: set[int] = set()
        for line in raw.splitlines():
            try:
                item = json.loads(line)
                if type(item["attempt"]) is not int or item["model"] != MODEL:
                    raise ValueError("invalid ledger entry")
                number = item["attempt"]
                if item["event"] == "reserved" and number == len(attempts) + 1:
                    attempts.append(item)
                elif (
                    item["event"] in {"succeeded", "failed"}
                    and 1 <= number <= len(attempts)
                    and number not in settled
                ):
                    settled.add(number)
                else:
                    raise ValueError("unexpected ledger transition")
            except (KeyError, TypeError, ValueError):
                raise GatewayError("gapgpt_corrupt_ledger") from None
        return attempts, settled

    @staticmethod
    def _append(journal: Any, data: dict[str, object]) -> None:
        journal.write(json.dumps(data, separators=(",", ":")) + "\n")
        journal.flush()
        os.fsync(journal.fileno())

    def reserve(self, identity: str) -> int:
        try:
            with self._open() as journal:
                attempts, _ = self._entries(journal)
                if len(attempts) >= MAX_LIVE_ATTEMPTS:
                    raise GatewayError("gapgpt_live_budget_exhausted")
                if any(item.get("identity") == identity for item in attempts):
                    raise GatewayError("gapgpt_attempt_already_reserved")
                number = len(attempts) + 1
                self._append(
                    journal,
                    {
                        "event": "reserved",
                        "attempt": number,
                        "model": MODEL,
                        "identity": identity,
                    },
                )
                return number
        except OSError:
            raise GatewayError("gapgpt_ledger_unavailable") from None

    def settle(
        self,
        number: int,
        status: Literal["succeeded", "failed"],
        *,
        code: str | None = None,
        result: Projected | None = None,
        diagnostics: ResponseDiagnostics | None = None,
    ) -> None:
        observed = result.response_diagnostics if result is not None else diagnostics
        try:
            with self._open() as journal:
                attempts, settled = self._entries(journal)
                if not 1 <= number <= len(attempts) or number in settled:
                    raise GatewayError("gapgpt_corrupt_ledger")
                self._append(
                    journal,
                    {
                        "event": status,
                        "attempt": number,
                        "model": MODEL,
                        "code": code,
                        "latency_ms": observed.latency_ms if observed else None,
                        "input_tokens": observed.input_tokens if observed else None,
                        "output_tokens": observed.output_tokens if observed else None,
                        "diagnostics": observed.model_dump(mode="json") if observed else None,
                    },
                )
        except OSError:
            raise GatewayError("gapgpt_ledger_unavailable") from None


def _assert_fence(db: Connection, lease: Lease) -> bool:
    job = db.execute(
        select(
            processing_jobs.c.state,
            processing_jobs.c.pipeline_version,
            processing_jobs.c.provider_bindings,
        )
        .where(processing_jobs.c.id == lease.event.job_id)
        .with_for_update()
    ).one()
    stage = db.execute(
        select(processing_stages)
        .where(
            processing_stages.c.id == lease.event.stage_id,
            processing_stages.c.job_id == lease.event.job_id,
        )
        .with_for_update()
    ).one()
    if (
        job.state not in ACTIVE
        or job.pipeline_version != "real-v1"
        or stage.name != "extract"
        or lease.name != "extract"
        or stage.state != "RUNNING"
        or stage.generation != lease.event.generation
        or stage.lease_token != lease.token
        or stage.lease_expires_at <= _time(db)
    ):
        raise GatewayError("gapgpt_fence_lost")
    return bool(job.provider_bindings == CUSTOMER_REAL_BINDINGS)


def assert_dispatch_authority(engine: Engine, lease: Lease) -> None:
    with engine.begin() as db:
        _assert_fence(db, lease)


def _read(db: Connection, lease: Lease, kind: str) -> Any:
    return db.scalar(
        select(processing_artifacts.c.body).where(
            processing_artifacts.c.stage_id == lease.event.stage_id,
            processing_artifacts.c.kind == kind,
        )
    )


def _append(
    db: Connection, lease: Lease, kind: str, body: dict[str, object], prompt_version: str
) -> None:
    db.execute(
        insert(processing_artifacts).values(
            stage_id=lease.event.stage_id,
            kind=kind,
            body=body,
            synthetic=False,
            contract_version="gapgpt-v2" if prompt_version == PROMPT_VERSION else "gapgpt-v1",
            provenance={"model": MODEL, "prompt_version": prompt_version},
        )
    )


def reserve(
    engine: Engine,
    lease: Lease,
    window: int,
    identity: str,
    ledger: Ledger | None,
    prompt_version: str = PROMPT_VERSION,
) -> int | Projected:
    if not 0 <= window < (MAX_WINDOWS if ledger is not None else MAX_CUSTOMER_WINDOWS):
        raise ValueError("window outside dispatch bound")
    with engine.begin() as db:
        if _assert_fence(db, lease) != (ledger is None):
            raise GatewayError("gapgpt_binding_drift")
        result = _read(db, lease, f"gapgpt_result_{window}")
        if result is not None:
            if result["identity"] != identity:
                raise GatewayError("gapgpt_binding_drift")
            return Projected.model_validate_json(json.dumps(result["projection"]))
        if _read(db, lease, f"gapgpt_reservation_{window}") is not None:
            raise GatewayError("gapgpt_attempt_already_reserved")
        # Operational reservations are durable in PostgreSQL per window. The
        # host ledger remains scoped to the isolated synthetic test harness.
        attempt = 1
        if ledger is not None:
            prior = db.scalar(
                select(processing_artifacts.c.id)
                .where(
                    processing_artifacts.c.stage_id == lease.event.stage_id,
                    processing_artifacts.c.kind.like("gapgpt_reservation_%"),
                )
                .limit(1)
            )
            if prior is not None:
                raise GatewayError("gapgpt_synthetic_run_cap")
            attempt = ledger.reserve(identity)
        _append(
            db,
            lease,
            f"gapgpt_reservation_{window}",
            {"identity": identity, "attempt": attempt},
            prompt_version,
        )
    return attempt


def record_result(
    engine: Engine, lease: Lease, window: int, identity: str, attempt: int, result: Projected
) -> None:
    with engine.begin() as db:
        _assert_fence(db, lease)
        reservation = _read(db, lease, f"gapgpt_reservation_{window}")
        if reservation != {"identity": identity, "attempt": attempt}:
            raise GatewayError("gapgpt_binding_drift")
        _append(
            db,
            lease,
            f"gapgpt_result_{window}",
            {
                "identity": identity,
                "projection": result.model_dump(mode="json"),
            },
            result.summary.provenance.prompt_version or PROMPT_VERSION,
        )
