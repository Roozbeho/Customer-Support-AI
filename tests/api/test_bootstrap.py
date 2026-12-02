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


@pytest.mark.contract
async def test_history_and_admission_openapi_contract():
    schema = create_app(Settings(_env_file=None)).openapi()
    paths = schema["paths"]
    legacy = [
        "/tickets/{ticket_id}/history",
        "/complaints/{complaint_id}/revisions",
        "/calls/{call_id}/transcripts",
    ]
    for suffix in legacy:
        response = paths["/api/v1" + suffix]["get"]["responses"]["200"]
        projection = response["content"]["application/json"]["schema"]
        assert projection.get("type") == "array" or all(
            alternative["type"] == "array" for alternative in projection["anyOf"]
        )
    for suffix in [
        "/tickets/{ticket_id}/history/page",
        "/tickets/{ticket_id}/complaints",
        "/complaints/{complaint_id}/revisions/page",
        "/calls/{call_id}/transcripts/segments",
        "/reviews/{review_id}/history",
        "/reviews/{review_id}/eligible-issues",
    ]:
        operation = paths["/api/v1" + suffix]["get"]
        params = {param["name"]: param["schema"] for param in operation["parameters"]}
        assert params["limit"]["default"] == 25
        assert params["limit"]["maximum"] == 100
        assert set(operation["responses"]) == {"200", "401", "403", "404", "422"}
        ref = operation["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
        projection = schema["components"]["schemas"][ref.split("/")[-1]]
        assert {"items", "next_cursor"} <= projection["properties"].keys()
    item = schema["components"]["schemas"]["TicketHistoryItem"]
    assert item["type"] == "object"
    assert {"actor_id", "reason", "details"}.isdisjoint(item["required"])
    audio = paths["/api/v1/calls/{call_id}/audio"]["get"]
    assert {"RecordingCookie": []} in audio["security"]
    assert {"HTTPBearer": []} in audio["security"]
    assert "Content-Range" in audio["responses"]["206"]["headers"]
    assert "Content-Range" in audio["responses"]["416"]["headers"]
    upload = paths["/api/v1/calls"]["post"]["responses"]
    assert {"202", "409", "413", "429", "503"} <= upload.keys()
    assert "Retry-After" in upload["429"]["headers"]
    assert "404" in paths["/api/v1/calls/registration-status"]["get"]["responses"]
    assert "409" in paths["/api/v1/tickets/{ticket_id}"]["patch"]["responses"]
