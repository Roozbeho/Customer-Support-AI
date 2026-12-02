"""Live list and aggregate parity for the SPA's approved cohort filters."""

from uuid import uuid4

import httpx
import pytest
from test_identity import _browser_token
from test_registration import sample_audio

pytestmark = pytest.mark.integration


def test_dashboard_and_call_list_half_open_cohort_and_cursor(infra):
    project, endpoint, _ = infra
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        token = _browser_token(client, project, endpoint, "synthetic-admin")
        auth = {"Authorization": f"Bearer {token}"}
        registered = []
        for instant in (
            "2026-03-09T20:29:59Z",
            "2026-03-09T20:30:00Z",
            "2026-03-10T12:00:00Z",
            "2026-03-10T20:30:00Z",
        ):
            response = client.post(
                "/api/v1/calls",
                headers={**auth, "Idempotency-Key": str(uuid4())},
                data={"recorded_at": instant},
                files={"audio": ("fixture.wav", sample_audio(), "audio/wav")},
            )
            assert response.status_code == 202, response.text
            registered.append(response.json())
        stats = client.get(
            "/api/v1/dashboard",
            headers=auth,
            params={"date_from": "2026-03-10", "date_to": "2026-03-10"},
        )
        assert stats.status_code == 200, stats.text
        assert stats.json()["calls"] == {
            "total": 2,
            "daily": [{"count": 2, "day": "2026-03-10"}],
            "states": {"QUEUED": 2},
        }
        filters = {
            "since": stats.json()["window_from"],
            "before": stats.json()["window_before"],
            "state": "QUEUED",
            "sort": "oldest",
            "limit": 1,
        }
        first = client.get("/api/v1/calls", headers=auth, params=filters)
        assert first.status_code == 200, first.text
        assert first.json()["items"][0]["id"] == registered[1]["call_id"]
        assert first.json()["items"][0]["latest_job"]["id"] == registered[1]["job_id"]
        filters["cursor"] = first.json()["next_cursor"]
        second = client.get("/api/v1/calls", headers=auth, params=filters)
        assert second.status_code == 200, second.text
        assert second.json()["items"][0]["id"] == registered[2]["call_id"]
        assert second.json()["next_cursor"] is None
        invalid = client.get("/api/v1/calls", headers=auth, params={**filters, "sort": "newest"})
        assert invalid.status_code == 422
        assert (
            client.get(
                "/api/v1/dashboard",
                headers=auth,
                params={"date_from": "2026-01-01", "date_to": "2026-12-01"},
            ).status_code
            == 422
        )
        assert client.get("/api/v1/dashboard").status_code == 401
