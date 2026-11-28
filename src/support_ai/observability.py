"""Internal dependency health and bounded Prometheus labels."""

from collections.abc import Awaitable, Callable
from urllib.parse import urlsplit

import anyio
import httpx
from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)
from redis.exceptions import RedisError
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError

from support_ai.errors import ApiError
from support_ai.persistence.schema_v1 import (
    SCHEMA_HEAD,
    audio_files,
    human_reviews,
    outbox_events,
    processing_stages,
    stage_attempts,
    upload_attempts,
)
from support_ai.persistence.storage import ObjectReference, S3Storage, StorageError

router = APIRouter(include_in_schema=False)
_STAGE_NAMES = ("validate_audio", "transcribe", "classify", "extract", "summarize", "route")
_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"}


class HttpMetrics:
    def __init__(self) -> None:
        self.registry = CollectorRegistry()
        self.requests = Counter(
            "support_http_requests",
            "Completed HTTP requests.",
            ("method", "route", "status_class"),
            registry=self.registry,
        )
        self.duration = Histogram(
            "support_http_duration_seconds",
            "HTTP request duration.",
            ("method", "route"),
            registry=self.registry,
        )

    def observe(self, method: str, route: str, status: int, elapsed: float) -> None:
        bounded_method = method if method in _METHODS else "OTHER"
        self.requests.labels(bounded_method, route, f"{status // 100}xx").inc()
        self.duration.labels(bounded_method, route).observe(elapsed)


async def database_ready(request: Request) -> bool:
    try:
        async with request.app.state.database() as session:
            revision = await session.scalar(text("SELECT version_num FROM alembic_version"))
            return bool(revision == SCHEMA_HEAD)
    except SQLAlchemyError:
        return False


@router.get("/health/dependencies")
async def dependencies(request: Request) -> Response:
    checks: dict[str, str] = {}
    config = request.app.state.settings

    async def redis() -> bool:
        return bool(await request.app.state.cache.ping())

    async def oidc() -> bool:
        async with request.app.state.oidc.http.stream("GET", config.oidc_jwks_url) as response:
            return bool(response.status_code == 200)

    async def broker() -> bool:
        address = urlsplit(config.rabbitmq_url.get_secret_value())
        connection = await anyio.connect_tcp(
            address.hostname or "rabbitmq",
            address.port or (5671 if address.scheme == "amqps" else 5672),
        )
        await connection.aclose()
        return True

    async def storage() -> bool:
        adapter: S3Storage | None = request.app.state.storage_reader
        if adapter is None:
            return False
        async with request.app.state.database() as session:
            recent = (
                await session.execute(
                    select(upload_attempts.c.bucket, upload_attempts.c.object_key)
                    .join(audio_files, audio_files.c.attempt_id == upload_attempts.c.id)
                    .where(audio_files.c.availability == "AVAILABLE")
                    .order_by(audio_files.c.created_at.desc())
                    .limit(1)
                )
            ).one_or_none()
        key = (
            ObjectReference(recent.bucket, recent.object_key)
            if recent
            else ObjectReference(config.storage_bucket, "calls/_health_probe_absent")
        )
        try:
            await anyio.to_thread.run_sync(adapter.head, key, abandon_on_cancel=True)
        except StorageError as error:
            return recent is None and error.code == "missing"
        return True

    async def check(name: str, probe: Callable[[], Awaitable[bool]]) -> None:
        try:
            with anyio.fail_after(3):
                checks[name] = "ok" if await probe() else "unavailable"
        except (OSError, TimeoutError, SQLAlchemyError, RedisError, httpx.HTTPError, StorageError):
            checks[name] = "unavailable"

    async with anyio.create_task_group() as group:
        for name, probe in (
            ("postgres", lambda: database_ready(request)),
            ("redis", redis),
            ("oidc", oidc),
            ("broker_transport", broker),
            ("storage", storage),
        ):
            group.start_soon(check, name, probe)
    ready = all(status == "ok" for status in checks.values())
    return JSONResponse(
        {"status": "ok" if ready else "degraded", "dependencies": checks},
        status_code=200 if ready else 503,
    )


@router.get("/metrics")
async def metrics(request: Request) -> Response:
    registry = CollectorRegistry()
    sessions = request.app.state.database
    try:
        async with sessions() as db:
            outcomes = (
                await db.execute(
                    select(
                        processing_stages.c.name,
                        stage_attempts.c.outcome,
                        func.count(),
                        func.sum(
                            func.extract(
                                "epoch", stage_attempts.c.finished_at - stage_attempts.c.created_at
                            )
                        ),
                    )
                    .select_from(stage_attempts.join(processing_stages))
                    .where(processing_stages.c.name.in_(_STAGE_NAMES))
                    .group_by(processing_stages.c.name, stage_attempts.c.outcome)
                )
            ).all()
            work = (
                await db.execute(
                    select(processing_stages.c.name, processing_stages.c.state, func.count())
                    .where(
                        processing_stages.c.name.in_(_STAGE_NAMES),
                        processing_stages.c.state.in_(("QUEUED", "RUNNING", "RETRY_PENDING")),
                    )
                    .group_by(processing_stages.c.name, processing_stages.c.state)
                )
            ).all()
            waiting = (
                select(func.count())
                .select_from(outbox_events)
                .where(outbox_events.c.confirmed_at.is_(None))
            )
            oldest = select(
                func.extract("epoch", func.clock_timestamp() - func.min(outbox_events.c.created_at))
            ).where(
                outbox_events.c.confirmed_at.is_(None),
            )
            reviews = (
                select(func.count())
                .select_from(human_reviews)
                .where(human_reviews.c.state == "OPEN")
            )
            missing = (
                select(func.count())
                .select_from(audio_files)
                .where(audio_files.c.availability.in_(("MISSING", "CORRUPT")))
            )
            totals = (
                await db.execute(
                    select(
                        waiting.scalar_subquery(),
                        oldest.scalar_subquery(),
                        reviews.scalar_subquery(),
                        missing.scalar_subquery(),
                    )
                )
            ).one()
    except SQLAlchemyError:
        raise ApiError(503, "metrics_unavailable", "Workflow metrics are unavailable.") from None

    attempts = Gauge(
        "support_stage_attempts",
        "Persisted stage attempts.",
        ("stage", "outcome"),
        registry=registry,
    )
    duration = Gauge(
        "support_stage_elapsed_seconds",
        "Total duration of persisted attempts.",
        ("stage", "outcome"),
        registry=registry,
    )
    bounded_outcomes = {
        "SUCCEEDED",
        "RETRY",
        "FAILED",
        "STALE",
        "CANCELLED",
        "EXPIRED",
        "RETRY_PENDING",
    }
    for stage, outcome, count, elapsed in outcomes:
        label = (
            outcome if outcome in bounded_outcomes else ("RUNNING" if outcome is None else "OTHER")
        )
        attempts.labels(stage, label).inc(count)
        if elapsed is not None:
            duration.labels(stage, label).inc(float(elapsed))
    stages = Gauge(
        "support_stage_work",
        "Persisted pending or active work.",
        ("stage", "state"),
        registry=registry,
    )
    for stage, state, count in work:
        stages.labels(stage, state).set(count)
    for name, description, value in (
        ("support_outbox_pending", "Events pending broker confirmation.", totals[0]),
        ("support_outbox_oldest_seconds", "Oldest pending outbox event age.", totals[1]),
        ("support_reviews_open", "Open human reviews.", totals[2]),
        ("support_audio_unavailable", "Confirmed missing or corrupt audio.", totals[3]),
    ):
        Gauge(name, description, registry=registry).set(max(float(value or 0), 0))
    http: HttpMetrics = request.app.state.http_metrics
    return Response(
        generate_latest(http.registry) + generate_latest(registry),
        headers={"Content-Type": CONTENT_TYPE_LATEST},
    )
