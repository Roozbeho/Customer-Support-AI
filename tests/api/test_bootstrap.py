import json

import httpx
import pytest
from fastapi import Request

from support_ai.api import create_app
from support_ai.errors import ApiError
from support_ai.settings import Settings

pytestmark = [pytest.mark.m01, pytest.mark.api, pytest.mark.asyncio]


async def test_application_lifecycle_and_openapi(caplog):
    caplog.set_level("INFO", logger="support_ai")
    app = create_app(Settings(_env_file=None))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client,
    ):
        assert (await client.get("/health/live")).json() == {"status": "ok"}
        schema = (await client.get("/openapi.json")).json()
        assert schema["info"]["version"] == "1.0.0"
        assert "/health/live" in schema["paths"]
    assert {"application_started", "application_stopped"} <= {
        record.msg for record in caplog.records
    }


async def test_bootstrap_readiness_reports_pending_dependencies():
    app = create_app(Settings(_env_file=None))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://test"
    ) as client:
        response = await client.get("/health/ready")
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "not_ready"


async def test_error_responses_and_logs_exclude_untrusted_values(caplog):
    caplog.set_level("INFO", logger="support_ai")
    app = create_app(Settings(_env_file=None))

    @app.get("/validation")
    def validate(number: int) -> int:
        return number

    @app.get("/failure")
    def fail() -> None:
        raise ValueError("private-exception")

    @app.get("/known")
    def known(request: Request) -> None:
        raise ApiError(409, "conflict", "Conflicting operation.")

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://test"
    ) as client:
        invalid = await client.get(
            "/validation?number=private-input", headers={"X-Request-ID": "private-header!!"}
        )
        missing = await client.get("/private-path")
        failure = await client.get("/failure?private-query=1")
        conflict = await client.get(
            "/known", headers={"X-Request-ID": "964d443a2ec34ef788dac37df57ac92e"}
        )
    assert [result.status_code for result in (invalid, missing, failure, conflict)] == [
        422,
        404,
        500,
        409,
    ]
    for result in (invalid, missing, failure, conflict):
        assert result.json()["error"]["request_id"] == result.headers["X-Request-ID"]
        assert "private" not in result.text
    assert conflict.headers["X-Request-ID"] == "964d443a2ec34ef788dac37df57ac92e"
    assert "private" not in caplog.text
    completed = [record for record in caplog.records if record.msg == "request_completed"]
    assert len(completed) == 4
    assert all(json.loads(record.event)["request_id"] for record in completed)
