import logging
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import uuid4

import anyio
import httpx
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from redis.asyncio import Redis
from starlette.exceptions import HTTPException

from support_ai.auth import OIDCVerifier
from support_ai.catalog import router as catalog_router
from support_ai.dashboard import router as dashboard_router
from support_ai.errors import ApiError, ErrorResponse
from support_ai.identity import router as identity_router
from support_ai.jobs import router as jobs_router
from support_ai.logging import log_event
from support_ai.observability import HttpMetrics, database_ready
from support_ai.observability import router as observability_router
from support_ai.persistence.database import async_engine, async_sessions
from support_ai.persistence.storage import S3Storage
from support_ai.recordings import router as recordings_router
from support_ai.registration import router as registration_router
from support_ai.reviews import router as reviews_router
from support_ai.run_views import router as run_views_router
from support_ai.security import CommandBodyLimit
from support_ai.security import router as security_router
from support_ai.settings import Settings
from support_ai.support_commands import router as support_commands_router
from support_ai.support_views import router as support_views_router
from support_ai.ticket_views import router as ticket_views_router

_REQUEST_ID = re.compile(r"[a-f0-9]{32}")


class SupportAPI(FastAPI):
    def openapi(self) -> dict[str, Any]:
        if self.openapi_schema is not None:
            return self.openapi_schema
        schema = super().openapi()
        schemas = schema.setdefault("components", {}).setdefault("schemas", {})
        model = ErrorResponse.model_json_schema(ref_template="#/components/schemas/{model}")
        schemas.update(model.pop("$defs", {}))
        schemas["ErrorResponse"] = model
        error = {
            "content": {
                "application/json": {"schema": {"$ref": "#/components/schemas/ErrorResponse"}}
            }
        }
        for path, methods in schema["paths"].items():
            if not path.startswith("/api/v1/"):
                continue
            for operation in methods.values():
                responses = operation.get("responses", {})
                if "422" in responses:
                    responses["422"] = {"description": "Request validation failed", **error}
                if operation.get("security"):
                    responses.setdefault("401", {"description": "Authentication required", **error})
                    responses.setdefault("403", {"description": "Access denied", **error})
        # Player-specific cookie names are selected with the documented player query ID.
        scheme = "RecordingCookie"
        schema["components"]["securitySchemes"][scheme] = {
            "type": "apiKey",
            "in": "cookie",
            "name": "support_recording",
            "description": (
                "Use support_recording_<player UUID without hyphens> when player is set."
            ),
        }
        recording = schema["paths"]["/api/v1/calls/{call_id}/audio"]["get"]
        recording.setdefault("security", []).append({scheme: []})
        return schema


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = async_engine(config)
        app.state.database = async_sessions(engine)
        storage = (
            S3Storage.from_file(
                config.s3_endpoint_url,
                config.s3_region,
                "reader",
                Path(config.s3_reader_secret_file),
            )
            if config.s3_reader_secret_file
            else None
        )
        uploader = (
            S3Storage.from_file(
                config.s3_endpoint_url,
                config.s3_region,
                "upload",
                Path(config.s3_uploader_secret_file),
            )
            if config.s3_uploader_secret_file
            else None
        )
        cache = Redis.from_url(
            config.redis_url.get_secret_value(),
            socket_connect_timeout=1,
            socket_timeout=1,
        )
        app.state.storage_reader = storage
        app.state.storage_uploader = uploader
        app.state.cache = cache
        app.state.upload_slots = anyio.CapacityLimiter(config.upload_concurrency)
        http = httpx.AsyncClient(timeout=3, follow_redirects=False, trust_env=False)
        app.state.oidc = OIDCVerifier(config, http)
        log_event("application_started", environment=config.environment)
        try:
            yield
        finally:
            await http.aclose()
            if storage is not None:
                storage.close()
            if uploader is not None:
                uploader.close()
            await cache.aclose()
            await engine.dispose()
            log_event("application_stopped", environment=config.environment)

    app = SupportAPI(
        title="Customer Support AI",
        version="1.0.0",
        lifespan=lifespan,
        debug=False,
    )
    app.state.settings = config
    app.state.http_metrics = HttpMetrics()
    app.add_middleware(CommandBodyLimit)
    app.include_router(observability_router)
    app.include_router(security_router)
    app.include_router(identity_router)
    app.include_router(catalog_router)
    app.include_router(dashboard_router)
    app.include_router(recordings_router)
    app.include_router(registration_router)
    app.include_router(jobs_router)
    app.include_router(support_views_router)
    app.include_router(support_commands_router)
    app.include_router(reviews_router)
    app.include_router(run_views_router)
    app.include_router(ticket_views_router)

    @app.middleware("http")
    async def request_context(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        supplied = request.headers.get("X-Request-ID", "")
        request.state.request_id = supplied if _REQUEST_ID.fullmatch(supplied) else uuid4().hex
        started = monotonic()
        try:
            response = await call_next(request)
        except Exception:
            log_event("request_failed", level=logging.ERROR, request_id=request.state.request_id)
            response = ApiError(500, "internal_error", "Internal server error.").response(request)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        if request.url.path.startswith("/api/v1/"):
            response.headers["Cache-Control"] = "private, no-store"
        elapsed = monotonic() - started
        route = getattr(request.scope.get("route"), "path", "unmatched")
        app.state.http_metrics.observe(request.method, route, response.status_code, elapsed)
        log_event(
            "request_completed",
            request_id=request.state.request_id,
            status=response.status_code,
            elapsed_ms=round(elapsed * 1000, 2),
        )
        return response

    @app.exception_handler(ApiError)
    async def api_error(request: Request, error: ApiError) -> Response:
        return error.response(request)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError) -> Response:
        return ApiError(422, "invalid_input", "Request validation failed.").response(request)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException) -> Response:
        return ApiError(
            error.status_code,
            f"http_{error.status_code}",
            "Request failed.",
            headers=error.headers,
        ).response(request)

    @app.get("/health/live")
    async def live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready")
    async def ready(request: Request) -> dict[str, str]:
        if hasattr(app.state, "database") and await database_ready(request):
            return {"status": "ready"}
        raise ApiError(
            503, "not_ready", "Application database is unavailable or requires migration."
        )

    return app
