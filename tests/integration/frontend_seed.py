"""Provision synthetic browser identities and data through real public contracts."""

import json
import os
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from test_history_pages import seed_segments
from test_identity import _browser_token
from test_registration import sample_audio
from test_worker import _db, _until

pytestmark = pytest.mark.integration
USERS = (
    ("synthetic-reviewer", "بازبین آزمایشی", "ai_reviewer", None, True),
    ("synthetic-ui-lead", "سرپرست آزمایشی", "department_manager", "logistics", True),
    ("synthetic-ui-agent", "کارشناس آزمایشی", "department_employee", "logistics", True),
    ("synthetic-ui-support", "همکار آزمایشی", "department_manager", "sales", True),
    ("synthetic-ui-outsider", "کارشناس واحد دیگر", "department_employee", "finance", True),
    ("synthetic-ui-auditor", "ممیز آزمایشی", "auditor", None, True),
    ("synthetic-ui-disabled", "حساب غیرفعال آزمایشی", "support_manager", None, False),
)


def test_seed_browser_roles_and_real_mock_pipeline(infra):
    project, endpoint, compose = infra
    assert project.startswith("support-test-")
    target = Path(os.environ["SUPPORT_FRONTEND_ARTIFACTS"]).parent / "browser-fixtures.json"
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        grants = {}
        for username, name, role, department, active in USERS:
            client.cookies.clear()
            token = _browser_token(client, project, endpoint, username)
            client.cookies.clear()
            admin = _browser_token(client, project, endpoint, "synthetic-admin")
            auth = {"Authorization": f"Bearer {admin}"}
            if department:
                result = client.get("/api/v1/departments", headers=auth)
                assert result.status_code == 200
                dept_ids = [
                    row["id"] for row in result.json()["items"] if row["code"] == department
                ]
                assert len(dept_ids) == 1
            else:
                dept_ids = []
            result = client.post(
                "/api/v1/users",
                json={
                    "access_token": token,
                    "display_name": name,
                    "roles": [role],
                    "departments": dept_ids,
                    "active": active,
                },
                headers={**auth, "Idempotency-Key": str(uuid4())},
            )
            assert result.status_code == 201, f"Could not enroll {username}"
            grants[username] = result.json()["id"]

        auth = {"Authorization": f"Bearer {admin}"}
        receipts = {}
        for scenario in ("low_confidence", "multiple_departments"):
            registered = client.post(
                "/api/v1/calls",
                data={"recorded_at": "2026-11-30T10:00:00Z", "scenario": scenario},
                files={"audio": ("fixture.wav", sample_audio(12), "audio/wav")},
                headers={**auth, "Idempotency-Key": str(uuid4())},
            )
            assert registered.status_code == 202
            receipts[scenario] = registered.json()

        low, multiple = receipts["low_confidence"], receipts["multiple_departments"]
        for job, state in ((low["job_id"], "NEEDS_REVIEW"), (multiple["job_id"], "COMPLETED")):
            _until(
                lambda job=job, state=state: (
                    _db(
                        compose,
                        project,
                        "SELECT state FROM processing_jobs WHERE id=:'job'::uuid;",
                        job,
                    )
                    == state
                )
            )
        admin = _browser_token(client, project, endpoint, "synthetic-admin")
        auth = {"Authorization": f"Bearer {admin}"}
        response = client.get("/api/v1/reviews", headers=auth, params={"job_id": low["job_id"]})
        assert response.status_code == 200
        (review,) = response.json()["items"]
        response = client.get(
            "/api/v1/tickets", headers=auth, params={"call_id": multiple["call_id"]}
        )
        assert response.status_code == 200
        (supporting,) = response.json()["items"]
        complaints = client.get(
            "/api/v1/complaints", headers=auth, params={"job_id": low["job_id"]}
        )
        assert complaints.status_code == 200
        (complaint,) = complaints.json()["items"]
        seed_segments(compose, project, low["job_id"])
        _db(
            compose,
            project,
            """
INSERT INTO ticket_status_history(ticket_id, action, state, reason, created_at)
SELECT t.id, 'paging', t.state, 'paging fixture', '2026-12-01T10:00:00Z'
FROM tickets t JOIN complaints c ON c.issue_id=t.issue_id
CROSS JOIN generate_series(1, 50)
WHERE c.job_id=:'job'::uuid;
""",
            multiple["job_id"],
        )
        target.write_text(
            json.dumps(
                {
                    "review": review["id"],
                    "call": low["call_id"],
                    "supportingTicket": supporting["id"],
                    "actor": grants,
                    "paging": {
                        "call": low["call_id"],
                        "job": low["job_id"],
                        "review": review["id"],
                        "ticket": supporting["id"],
                        "complaint": complaint["id"],
                    },
                }
            )
        )
