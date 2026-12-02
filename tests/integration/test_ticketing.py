from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

import httpx
import pytest
from test_identity import _browser_token
from test_worker import _db, _send, _until
from test_worker import worker_stack as worker_stack

pytestmark = [pytest.mark.integration, pytest.mark.m11]


def _post(client, path, auth, body=None):
    return client.post(path, headers={**auth, "Idempotency-Key": str(uuid4())}, json=body)


def _auth(client, project, endpoint, username="synthetic-admin"):
    client.cookies.clear()
    token = _browser_token(client, project, endpoint, username)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def ticket_stack(worker_stack):
    project, endpoint, _ = worker_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        auth = _auth(client, project, endpoint)
        policies = client.get("/api/v1/routing-policies", headers=auth).json()["items"]
        baseline = next(policy for policy in policies if policy["revision"] == 1)
        prior = next(policy for policy in policies if policy["active"])
        assert _post(client, f"/api/v1/routing-policies/{baseline['id']}/activate", auth).is_success
        try:
            yield worker_stack
        finally:
            assert _post(
                client, f"/api/v1/routing-policies/{prior['id']}/activate", auth
            ).is_success


def _wait(compose, project, job, expected):
    _until(
        lambda: (
            _db(compose, project, "SELECT state FROM processing_jobs WHERE id=:'job'::uuid;", job)
            == expected
        )
    )


@pytest.mark.parametrize(
    ("scenario", "state", "counts"),
    [
        pytest.param(
            "no_complaint", "COMPLETED", "0|0|0|0", marks=(pytest.mark.e03, pytest.mark.e2e)
        ),
        ("single_logistics", "COMPLETED", "1|1|1|0"),
        pytest.param(
            "multiple_complaints", "COMPLETED", "2|2|2|0", marks=(pytest.mark.e02, pytest.mark.e2e)
        ),
        pytest.param(
            "multiple_departments", "COMPLETED", "1|1|2|0", marks=(pytest.mark.e02, pytest.mark.e2e)
        ),
        ("unknown", "NEEDS_REVIEW", "1|0|0|1"),
        pytest.param(
            "invalid_evidence", "NEEDS_REVIEW", "1|0|0|1", marks=(pytest.mark.e10, pytest.mark.e2e)
        ),
        ("resolved", "NEEDS_REVIEW", "1|0|0|1"),
        ("mixed_validation", "NEEDS_REVIEW", "2|1|1|1"),
    ],
)
def test_persisted_route_effects(ticket_stack, scenario, state, counts):
    project, endpoint, compose = ticket_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, _ = _send(client, project, endpoint, scenario)
    _wait(compose, project, job, state)
    assert (
        _db(
            compose,
            project,
            """
SELECT count(DISTINCT c.id), count(DISTINCT t.id), count(DISTINCT d.id),
    (SELECT count(*) FROM human_reviews WHERE job_id=:'job'::uuid)
FROM complaints c LEFT JOIN tickets t ON t.issue_id=c.issue_id
LEFT JOIN department_assignments d ON d.issue_id=c.issue_id
WHERE c.job_id=:'job'::uuid;
""",
            job,
        )
        == counts
    )


def _items(client, path, auth, **filters):
    result = client.get(f"/api/v1/{path}", headers=auth, params=filters)
    assert result.status_code == 200, result.text
    return result.json()["items"]


def test_reprocess_requires_human_link_and_keeps_ticket_identity(ticket_stack):
    project, endpoint, compose = ticket_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, auth = _send(client, project, endpoint, "single_logistics")
        _wait(compose, project, job, "COMPLETED")
        call = client.get(f"/api/v1/jobs/{job}", headers=auth).json()["call_id"]
        (ticket,) = _items(client, "tickets", auth, call_id=call)
        segments = f"/api/v1/calls/{call}/transcripts/segments"
        original = client.get(segments, headers=auth, params={"job_id": job})
        assert original.status_code == 200 and original.json()["items"]
        headers = {**auth, "Idempotency-Key": str(uuid4())}
        path = f"/api/v1/calls/{call}/reprocess"
        body = {
            "expected_version": client.get(f"/api/v1/jobs/{job}", headers=auth).json()["version"],
            "reason": "Verify same issue with a new extraction",
        }
        response = client.post(path, headers=headers, json=body)
        assert response.status_code == 202, response.text
        second = response.json()["job_id"]
        assert client.post(path, headers=headers, json=body).json()["job_id"] == second
        _wait(compose, project, second, "NEEDS_REVIEW")
        new_segments = client.get(segments, headers=auth, params={"job_id": second})
        assert new_segments.status_code == 200 and new_segments.json()["items"]
        assert new_segments.json()["transcript"]["id"] != original.json()["transcript"]["id"]
        foreign = client.get(
            segments,
            headers=auth,
            params={
                "job_id": second,
                "start_segment_id": original.json()["items"][0]["id"],
            },
        )
        assert foreign.status_code == 404
        assert client.get(segments, headers=auth, params={"job_id": job}).json() == original.json()
        (review,) = _items(client, "reviews", auth, job_id=second)
        command = {
            "expected_version": review["version"],
            "reason": "Existing issue evidenced again",
            "disposition": "link",
            "issue_id": ticket["issue_id"],
        }
        route = f"/api/v1/reviews/{review['id']}/approve"
        with ThreadPoolExecutor(max_workers=2) as pool:
            requests = [pool.submit(_post, client, route, auth, command) for _ in range(2)]
            assert sorted(f.result().status_code for f in requests) == [200, 409]
        _wait(compose, project, second, "COMPLETED")
        (linked,) = _items(client, "tickets", auth, call_id=call)
        assert linked["id"] == ticket["id"]
        assert (
            _db(
                compose,
                project,
                """
SELECT count(DISTINCT c.extraction_id), count(DISTINCT c.issue_id), count(DISTINCT t.id)
FROM complaints c JOIN tickets t ON c.issue_id=t.issue_id
WHERE c.call_id = (SELECT call_id FROM processing_jobs WHERE id=:'job'::uuid);
""",
                second,
            )
            == "2|1|1"
        )


@pytest.mark.e11
@pytest.mark.e2e
def test_supporting_department_can_read_approved_evidence_but_cannot_transition(ticket_stack):
    project, endpoint, compose = ticket_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, admin = _send(client, project, endpoint, "multiple_departments")
        _wait(compose, project, job, "COMPLETED")
        call = client.get(f"/api/v1/jobs/{job}", headers=admin).json()["call_id"]
        (ticket,) = _items(client, "tickets", admin, call_id=call)
        (complaint,) = _items(client, "complaints", admin, call_id=call)
        departments = {x["code"]: x["id"] for x in _items(client, "departments", admin)}
        scoped = _auth(client, project, endpoint, "synthetic-reviewer")
        token = scoped["Authorization"].split()[1]
        local = client.get("/api/v1/users/me", headers=scoped)
        if local.status_code == 403:
            created = _post(
                client,
                "/api/v1/users",
                admin,
                {
                    "roles": ["department_manager"],
                    "departments": [departments["sales"]],
                    "access_token": token,
                },
            )
            assert created.status_code == 201, created.text
            identity = created.json()
            previous = {"roles": ["super_admin"], "departments": []}
        else:
            identity = client.get(f"/api/v1/users/{local.json()['id']}", headers=admin).json()
            previous = {"roles": identity["roles"], "departments": identity["departments"]}
            changed = client.patch(
                f"/api/v1/users/{identity['id']}",
                headers=admin,
                json={
                    "roles": ["department_manager"],
                    "departments": [departments["sales"]],
                    "expected_version": identity["version"],
                },
            )
            assert changed.is_success, changed.text
            identity = changed.json()
        try:
            assert [x["id"] for x in _items(client, "tickets", scoped, call_id=call)] == [
                ticket["id"]
            ]
            path = f"/api/v1/complaints/{complaint['id']}"
            evidence = client.get(f"{path}/evidence", headers=scoped)
            assert evidence.status_code == 200
            assert "تأخیر" in evidence.json()[0]["text"]
            assert "شماره فروش" not in evidence.text
            (revision,) = client.get(f"{path}/revisions", headers=scoped).json()
            assert revision["actor_id"] is None
            for sort in ("oldest", "newest"):
                page = client.get(f"{path}/revisions/page", headers=scoped, params={"sort": sort})
                assert page.status_code == 200
                assert page.json() == {"items": [revision], "next_cursor": None}
            history_path = f"/api/v1/tickets/{ticket['id']}/history"
            manager_page = client.get(f"{history_path}/page", headers=admin, params={"limit": 1})
            assert manager_page.status_code == 200
            assert "actor_id" in manager_page.json()["items"][0]
            _db(
                compose,
                project,
                """
INSERT INTO ticket_status_history(ticket_id, action, state, reason)
SELECT t.id, 'paging', t.state, 'manager only reason'
FROM tickets t JOIN complaints c ON c.issue_id=t.issue_id
WHERE c.job_id=:'job'::uuid;
""",
                job,
            )
            first = client.get(f"{history_path}/page", headers=scoped, params={"limit": 1})
            assert first.status_code == 200
            cursor = first.json()["next_cursor"]
            assert cursor
            assert set(first.json()["items"][0]) == {
                "id",
                "state",
                "previous_state",
                "created_at",
                "action",
            }
            assert (
                client.get(
                    f"{history_path}/page", headers=admin, params={"cursor": cursor}
                ).status_code
                == 422
            )
            related = client.get(f"/api/v1/tickets/{ticket['id']}/complaints", headers=scoped)
            assert related.status_code == 200
            assert related.json()["items"] == [{"id": complaint["id"]}]

            local_day = (
                datetime.fromisoformat(ticket["created_at"])
                .astimezone(ZoneInfo("Asia/Tehran"))
                .date()
                .isoformat()
            )
            dash = client.get(
                "/api/v1/dashboard",
                headers=scoped,
                params={
                    "date_from": local_day,
                    "date_to": local_day,
                    "department_id": departments["sales"],
                },
            )
            assert dash.status_code == 200
            totals = dash.json()
            assert "calls" not in totals and "reviews" not in totals
            window = {
                "created_since": totals["window_from"],
                "created_before": totals["window_before"],
                "department_id": departments["sales"],
                "limit": 100,
            }
            for collection in ("tickets", "complaints"):
                filters = {
                    **window,
                    **({"latest_run": "true"} if collection == "complaints" else {}),
                }
                count = 0
                while True:
                    page = client.get(f"/api/v1/{collection}", headers=scoped, params=filters)
                    assert page.status_code == 200
                    result = page.json()
                    count += len(result["items"])
                    if not result["next_cursor"]:
                        break
                    filters["cursor"] = result["next_cursor"]
                assert count > 0
                assert totals[collection]["total"] == count
            assert {row["department_id"] for row in totals["workload"]} == {departments["sales"]}
            denied = client.get(
                "/api/v1/dashboard",
                headers=scoped,
                params={
                    "date_from": local_day,
                    "date_to": local_day,
                    "department_id": departments["finance"],
                },
            )
            assert denied.status_code == 404
            assert client.get(f"{path}/predictions", headers=scoped).status_code == 404
            assert client.get(f"/api/v1/calls/{call}/audio", headers=scoped).status_code == 404
            assert (
                _post(
                    client,
                    f"/api/v1/tickets/{ticket['id']}/transition",
                    scoped,
                    {
                        "expected_version": ticket["version"],
                        "reason": "test scope",
                        "state": "REJECTED",
                    },
                ).status_code
                == 403
            )
            changed = client.patch(
                f"/api/v1/users/{identity['id']}",
                headers=admin,
                json={
                    "roles": ["department_manager"],
                    "departments": [departments["finance"]],
                    "expected_version": identity["version"],
                },
            )
            assert changed.is_success, changed.text
            identity = changed.json()
            assert _items(client, "tickets", scoped, call_id=call) == []
            assert _items(client, "complaints", scoped, call_id=call) == []
            assert (
                client.get(f"/api/v1/tickets/{ticket['id']}/history", headers=scoped).status_code
                == 404
            )
            denied = client.get(f"{history_path}/page", headers=scoped, params={"cursor": cursor})
            assert denied.status_code == 404
            assert denied.json()["error"]["details"] == {}
            assert (
                client.get(f"/api/v1/tickets/{ticket['id']}/complaints", headers=scoped).status_code
                == 404
            )
            assert client.get(f"{path}/evidence", headers=scoped).status_code == 404
        finally:
            restored = client.patch(
                f"/api/v1/users/{identity['id']}",
                headers=admin,
                json={**previous, "expected_version": identity["version"]},
            )
            assert restored.is_success, restored.text


def test_department_deactivation_before_route_requires_review(ticket_stack):
    project, endpoint, compose = ticket_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        compose("stop", "worker-routing")
        try:
            job, admin = _send(client, project, endpoint, "single_logistics")
            _until(
                lambda: (
                    _db(
                        compose,
                        project,
                        """
                SELECT state FROM processing_stages WHERE job_id=:'job'::uuid AND name='route';
            """,
                        job,
                    )
                    == "QUEUED"
                )
            )
            before = next(
                item for item in _items(client, "departments", admin) if item["code"] == "logistics"
            )
            department = f"/api/v1/departments/{before['id']}"
            deactivated = client.patch(
                department,
                headers=admin,
                json={"expected_version": before["version"], "active": False},
            )
            assert deactivated.status_code == 200, deactivated.text
        finally:
            compose("up", "-d", "--wait", "worker-routing")
        try:
            _wait(compose, project, job, "NEEDS_REVIEW")
            (review,) = _items(client, "reviews", admin, job_id=job)
            assert review["reason_code"] == "inactive_department"
            assert (
                _post(
                    client,
                    f"/api/v1/reviews/{review['id']}/approve",
                    admin,
                    {"expected_version": review["version"], "reason": "Verify original evidence"},
                ).status_code
                == 409
            )
            assert (
                _db(
                    compose,
                    project,
                    """
                SELECT count(*) FROM complaints c JOIN tickets t ON t.issue_id=c.issue_id
                WHERE c.job_id=:'job'::uuid;
            """,
                    job,
                )
                == "0"
            )
        finally:
            active = client.patch(
                department,
                headers=admin,
                json={"expected_version": deactivated.json()["version"], "active": True},
            )
            assert active.status_code == 200, active.text
        approved = _post(
            client,
            f"/api/v1/reviews/{review['id']}/approve",
            admin,
            {"expected_version": review["version"], "reason": "Verify original evidence"},
        )
        assert approved.status_code == 200, approved.text
        _wait(compose, project, job, "COMPLETED")


def test_low_confidence_review_and_ticket_history(ticket_stack):
    project, endpoint, compose = ticket_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, admin = _send(client, project, endpoint, "low_confidence")
        _wait(compose, project, job, "NEEDS_REVIEW")
        call = client.get(f"/api/v1/jobs/{job}", headers=admin).json()["call_id"]
        (review,) = _items(client, "reviews", admin, job_id=job)
        assert review["reason_code"] == "low_confidence"
        assert _items(client, "tickets", admin, call_id=call) == []
        record = f"/api/v1/reviews/{review['id']}"
        complaint_path = f"/api/v1/complaints/{review['complaint_id']}"
        before = client.get(complaint_path, headers=admin)
        assert before.status_code == 200 and before.json()["summary"]
        result = _post(
            client,
            f"{record}/approve",
            admin,
            {"expected_version": review["version"], "reason": "Original transcript confirms delay"},
        )
        assert result.status_code == 200, result.text
        after = client.get(complaint_path, headers=admin)
        assert after.status_code == 200 and after.json()["approved"]
        assert after.json()["summary"] == before.json()["summary"]
        (ticket,) = _items(client, "tickets", admin, call_id=call)
        route = f"/api/v1/tickets/{ticket['id']}"
        rejected = _post(
            client,
            f"{route}/transition",
            admin,
            {
                "expected_version": ticket["version"],
                "state": "REJECTED",
                "reason": "Synthetic test disposition",
            },
        )
        assert rejected.status_code == 200, rejected.text
        history = client.get(f"{route}/history", headers=admin).json()
        assert [(item["previous_state"], item["state"]) for item in history] == [
            (None, "OPEN"),
            ("OPEN", "REJECTED"),
        ]
        assert (
            _db(
                compose,
                project,
                """
            SELECT count(*) FILTER (WHERE r.approved), count(*) FILTER (WHERE NOT r.approved),
                (SELECT count(*) FROM model_predictions WHERE job_id=:'job'::uuid)
            FROM complaint_revisions r JOIN complaints c ON c.id=r.complaint_id
            WHERE c.job_id=:'job'::uuid;
        """,
                job,
            )
            == "1|1|1"
        )


@pytest.mark.e04
@pytest.mark.e2e
def test_assigned_reviewer_and_primary_employee_scope(ticket_stack):
    project, endpoint, compose = ticket_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, admin = _send(client, project, endpoint, "low_confidence")
        _wait(compose, project, job, "NEEDS_REVIEW")
        (review,) = _items(client, "reviews", admin, job_id=job)
        subject = _auth(client, project, endpoint, "synthetic-reviewer")
        me = client.get("/api/v1/users/me", headers=subject)
        if me.status_code == 403:
            created = _post(
                client,
                "/api/v1/users",
                admin,
                {
                    "roles": ["ai_reviewer"],
                    "access_token": subject["Authorization"].split()[1],
                },
            )
            assert created.status_code == 201, created.text
            user = created.json()
            previous = {"roles": ["super_admin"], "departments": []}
        else:
            user = client.get(f"/api/v1/users/{me.json()['id']}", headers=admin).json()
            previous = {"roles": user["roles"], "departments": user["departments"]}
            changed = client.patch(
                f"/api/v1/users/{user['id']}",
                headers=admin,
                json={"roles": ["ai_reviewer"], "expected_version": user["version"]},
            )
            assert changed.is_success, changed.text
            user = changed.json()
        try:
            review_path = f"/api/v1/reviews/{review['id']}"
            complaint_path = f"/api/v1/complaints/{review['complaint_id']}"
            assert _items(client, "reviews", subject, job_id=job) == []
            assert client.get(f"{complaint_path}/evidence", headers=subject).status_code == 404
            assigned = _post(
                client,
                f"{review_path}/assign",
                admin,
                {
                    "reviewer_id": user["id"],
                    "expected_version": review["version"],
                    "reason": "Assign synthetic review",
                },
            )
            assert assigned.status_code == 200, assigned.text
            assert client.get(review_path, headers=subject).status_code == 200
            workspace = client.get(f"{review_path}/workspace", headers=subject)
            assert workspace.status_code == 200, workspace.text
            assert workspace.json()["call_id"] is None
            assert workspace.json()["issues"] == []
            excerpt = workspace.json()["evidence"][0]
            broader = _post(
                client,
                f"{review_path}/correct",
                subject,
                {
                    "expected_version": assigned.json()["version"],
                    "reason": "Out of scope",
                    "title": "Synthetic",
                    "disposition": "no_ticket",
                    "evidence": [
                        {
                            "segment_id": excerpt["segment_id"],
                            "start": excerpt["start_offset"],
                            "end": excerpt["end_offset"] + 1,
                        }
                    ],
                },
            )
            assert broader.status_code == 422, broader.text
            assert client.get(f"{complaint_path}/evidence", headers=subject).status_code == 200
            assert client.get(f"{complaint_path}/predictions", headers=subject).status_code == 404
            for collection in ("history", "eligible-issues"):
                assert client.get(f"{review_path}/{collection}", headers=subject).status_code == 403
            key = str(uuid4())
            resolved = client.post(
                f"{review_path}/approve",
                headers={**subject, "Idempotency-Key": key},
                json={
                    "expected_version": assigned.json()["version"],
                    "reason": "Confirm original evidence",
                },
            )
            assert resolved.status_code == 200, resolved.text
            assert client.get(review_path, headers=subject).status_code == 404
            receipt_path = f"{review_path}/receipt?action=approve"
            receipt = client.get(receipt_path, headers={**subject, "Idempotency-Key": key})
            assert receipt.status_code == 200, receipt.text
            assert receipt.json() == {
                "id": review["id"],
                "state": "APPROVED",
                "version": resolved.json()["version"],
            }
            assert (
                client.get(
                    receipt_path,
                    headers={**admin, "Idempotency-Key": key},
                ).status_code
                == 404
            )
            assert client.get(f"{complaint_path}/evidence", headers=subject).status_code == 404

            _db(
                compose,
                project,
                """
UPDATE idempotency_keys SET expires_at=clock_timestamp() - interval '1 second'
WHERE operation='review.approve' AND key=:'job';
""",
                key,
            )
            expired = client.get(receipt_path, headers={**subject, "Idempotency-Key": key})
            assert expired.status_code == 404

            dept = next(d for d in _items(client, "departments", admin) if d["code"] == "logistics")
            changed = client.patch(
                f"/api/v1/users/{user['id']}",
                headers=admin,
                json={
                    "roles": ["department_employee"],
                    "departments": [dept["id"]],
                    "expected_version": user["version"],
                },
            )
            assert changed.status_code == 200, changed.text
            user = changed.json()
            denied_receipt = client.get(receipt_path, headers={**subject, "Idempotency-Key": key})
            assert denied_receipt.status_code == 403
            call = client.get(f"/api/v1/jobs/{job}", headers=admin).json()["call_id"]
            (ticket,) = _items(client, "tickets", subject, call_id=call)
            ticket_path = f"/api/v1/tickets/{ticket['id']}"
            transition = {
                "state": "IN_PROGRESS",
                "reason": "Begin handling",
                "expected_version": ticket["version"],
            }
            assert (
                _post(client, f"{ticket_path}/transition", subject, transition).status_code == 403
            )
            assigned = _post(
                client,
                f"{ticket_path}/assign",
                admin,
                {
                    "assignee_id": user["id"],
                    "expected_version": ticket["version"],
                    "reason": "Assign to the primary department employee",
                },
            )
            assert assigned.status_code == 200, assigned.text
            visible = client.get(f"{ticket_path}/workspace", headers=subject)
            assert visible.status_code == 200, visible.text
            assert visible.json()["allowed_transitions"] == ["IN_PROGRESS"]
            assert not visible.json()["can_assign"]
            assert not visible.json()["can_edit"]
            assert (
                client.get(f"{ticket_path}/eligible-assignees", headers=subject).status_code == 403
            )
            transition["expected_version"] = assigned.json()["version"]
            progressed = _post(client, f"{ticket_path}/transition", subject, transition)
            assert progressed.status_code == 200, progressed.text
            assert progressed.json()["state"] == "IN_PROGRESS"
            history = client.get(f"{ticket_path}/history", headers=subject).json()
            assert [event["state"] for event in history] == ["OPEN", "ASSIGNED", "IN_PROGRESS"]
            assert all("reason" not in event for event in history)
            response = client.get(f"{ticket_path}/history/page", headers=subject)
            assert response.status_code == 200
            paged = response.json()
            assert paged["next_cursor"] is None
            assert [event["id"] for event in paged["items"]] == [event["id"] for event in history]
            assert all(
                {"actor_id", "reason", "details"}.isdisjoint(event) for event in paged["items"]
            )
        finally:
            restored = client.patch(
                f"/api/v1/users/{user['id']}",
                headers=admin,
                json={**previous, "expected_version": user["version"]},
            )
            assert restored.status_code == 200, restored.text


def test_correction_rejects_foreign_evidence_and_preserves_original_candidate(ticket_stack):
    project, endpoint, compose = ticket_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, admin = _send(client, project, endpoint, "invalid_evidence")
        _wait(compose, project, job, "NEEDS_REVIEW")
        (review,) = _items(client, "reviews", admin, job_id=job)
        route = f"/api/v1/reviews/{review['id']}"
        assert (
            _post(
                client,
                f"{route}/approve",
                admin,
                {"expected_version": review["version"], "reason": "Test invalid evidence"},
            ).status_code
            == 422
        )
        call = client.get(f"/api/v1/jobs/{job}", headers=admin).json()["call_id"]
        originals = client.get(f"/api/v1/calls/{call}/transcripts", headers=admin)
        assert originals.status_code == 200, originals.text
        source = originals.json()[0]["segments"][0]
        assert source["start_ms"] == 0 and source["end_ms"] > 0
        assert "تأخیر" in source["original_text"]
        segment = source["id"]
        correction = {
            "expected_version": review["version"],
            "reason": "Select matching source segment",
            "title": "تأخیر سفارش",
            "primary": "logistics",
            "evidence": [{"segment_id": str(uuid4()), "start": 0, "end": 8}],
        }
        assert _post(client, f"{route}/correct", admin, correction).status_code == 422
        correction["evidence"][0]["segment_id"] = segment
        corrected = _post(client, f"{route}/correct", admin, correction)
        assert corrected.status_code == 200, corrected.text
        assert corrected.json()["state"] == "CORRECTED"
        _wait(compose, project, job, "COMPLETED")
        assert (
            _db(
                compose,
                project,
                """
            SELECT string_agg(r.revision::text || ':' || r.approved::text, ',' ORDER BY r.revision)
            FROM complaint_revisions r JOIN complaints c ON c.id=r.complaint_id
            WHERE c.job_id=:'job'::uuid;
        """,
                job,
            )
            == "1:false,2:true"
        )

        unknown, admin = _send(client, project, endpoint, "insufficient_information")
        _wait(compose, project, unknown, "NEEDS_REVIEW")
        (rejected,) = _items(client, "reviews", admin, job_id=unknown)
        assert rejected["complaint_id"] is None
        result = _post(
            client,
            f"/api/v1/reviews/{rejected['id']}/reject",
            admin,
            {"expected_version": rejected["version"], "reason": "Insufficient evidence"},
        )
        assert result.status_code == 200, result.text
        _wait(compose, project, unknown, "COMPLETED")


@pytest.mark.m14
def test_ticket_department_reassignment_and_terminal_transitions(ticket_stack):
    project, endpoint, compose = ticket_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, admin = _send(client, project, endpoint, "multiple_departments")
        _wait(compose, project, job, "COMPLETED")
        call = client.get(f"/api/v1/jobs/{job}", headers=admin).json()["call_id"]
        (ticket,) = _items(client, "tickets", admin, call_id=call)
        path = f"/api/v1/tickets/{ticket['id']}"
        command = {"expected_version": ticket["version"], "reason": "Correct ownership"}
        assert client.patch(path, headers=admin, json=command).status_code == 422
        assert (
            client.patch(
                path,
                headers=admin,
                json={
                    **command,
                    "primary": "finance",
                    "supporting": ["finance"],
                },
            ).status_code
            == 422
        )
        assert (
            client.patch(
                path,
                headers=admin,
                json={
                    **command,
                    "primary": "unavailable",
                },
            ).status_code
            == 409
        )
        changed = client.patch(
            path,
            headers=admin,
            json={
                **command,
                "primary": "finance",
                "supporting": ["logistics"],
                "priority": 4,
            },
        )
        assert changed.status_code == 200, changed.text
        assert changed.json()["priority"] == 4
        assert (
            _db(
                compose,
                project,
                """
SELECT string_agg(d.code || ':' || a.role, ',' ORDER BY d.code)
FROM department_assignments a JOIN departments d ON d.id=a.department_id
JOIN complaints c ON c.id=a.complaint_id WHERE c.job_id=:'job'::uuid AND a.ended_at IS NULL;
""",
                job,
            )
            == "finance:PRIMARY,logistics:SUPPORTING"
        )
        assert (
            client.patch(
                path,
                headers=admin,
                json={
                    **command,
                    "priority": 5,
                },
            ).status_code
            == 409
        )
        updated = changed.json()
        rejected = _post(
            client,
            f"{path}/transition",
            admin,
            {
                "expected_version": updated["version"],
                "state": "REJECTED",
                "reason": "End fixture",
            },
        )
        assert rejected.status_code == 200, rejected.text
        assert (
            _post(
                client,
                f"{path}/assign",
                admin,
                {
                    "expected_version": rejected.json()["version"],
                    "assignee_id": None,
                    "reason": "Terminal records reject assignment changes",
                },
            ).status_code
            == 409
        )


@pytest.mark.m14
def test_administrator_validation_and_read_projections(ticket_stack):
    project, endpoint, compose = ticket_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, admin = _send(client, project, endpoint, "no_complaint")
        _wait(compose, project, job, "COMPLETED")
        record = client.get(f"/api/v1/jobs/{job}", headers=admin).json()
        call = record["call_id"]
        assert [
            row["id"] for row in _items(client, "jobs", admin, call_id=call, state="completed")
        ] == [job]
        assert (
            client.get(f"/api/v1/calls/{call}/processing-status", headers=admin).json()["job_id"]
            == job
        )
        assert client.get(f"/api/v1/jobs/{uuid4()}/stages", headers=admin).status_code == 404
        assert (
            _post(
                client,
                f"/api/v1/jobs/{uuid4()}/retry",
                admin,
                {
                    "expected_version": 1,
                    "reason": "Missing job",
                },
            ).status_code
            == 404
        )
        assert (
            _post(
                client,
                f"/api/v1/jobs/{job}/retry",
                admin,
                {
                    "expected_version": record["version"] + 1,
                    "reason": "Stale version",
                },
            ).status_code
            == 409
        )
        users = client.get("/api/v1/users", headers=admin)
        assert users.status_code == 200
        ids = [user["id"] for user in users.json()]
        assert ids and ids == sorted(ids)
        next_page = client.get("/api/v1/users", headers=admin, params={"after": ids[0]})
        assert next_page.status_code == 200
        assert all(user["id"] > ids[0] for user in next_page.json())
        me = client.get("/api/v1/users/me", headers=admin).json()["id"]
        stored = client.get(f"/api/v1/users/{me}", headers=admin).json()
        for role in ("invalid_role", "integration_service"):
            invalid = client.patch(
                f"/api/v1/users/{me}",
                headers=admin,
                json={
                    "expected_version": stored["version"],
                    "roles": [role],
                },
            )
            assert invalid.status_code == 422

        compose("stop", "publisher")
        try:
            path = f"/api/v1/calls/{call}/reprocess"
            command = {"expected_version": record["version"], "reason": "Review original policy"}
            headers = {**admin, "Idempotency-Key": str(uuid4())}
            queued = client.post(path, headers=headers, json=command)
            assert queued.status_code == 202, queued.text
            conflict = client.post(
                path, headers=headers, json={**command, "reason": "Different input"}
            )
            assert conflict.status_code == 409
            assert conflict.json()["error"]["code"] == "idempotency_conflict"
            latest = client.get(f"/api/v1/jobs/{queued.json()['job_id']}", headers=admin).json()
            active = _post(client, path, admin, {**command, "expected_version": latest["version"]})
            assert active.status_code == 409
            assert active.json()["error"]["code"] == "active_run"
        finally:
            compose("up", "-d", "--wait", "publisher")


@pytest.mark.parametrize("threshold", [0, 0.8])
def test_review_classifier_score_regressions(ticket_stack, threshold):
    project, endpoint, compose = ticket_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        admin = _auth(client, project, endpoint)
        prior = next(row for row in _items(client, "routing-policies", admin) if row["active"])
        policy = _post(
            client,
            "/api/v1/routing-policies",
            admin,
            {
                "name": f"Review regression {threshold}",
                "threshold": threshold,
                "department_codes": ["logistics", "finance", "sales"],
            },
        )
        assert policy.status_code == 201, policy.text
        activate = f"/api/v1/routing-policies/{policy.json()['id']}/activate"
        assert _post(client, activate, admin).status_code == 200
        try:
            for scenario, state in (
                ("review_empty_scores", "FAILED"),
                ("review_missing_score", "NEEDS_REVIEW"),
            ):
                job, admin = _send(client, project, endpoint, scenario)
                _wait(compose, project, job, state)
                call = client.get(f"/api/v1/jobs/{job}", headers=admin).json()["call_id"]
                assert _items(client, "tickets", admin, call_id=call) == []
                if state == "NEEDS_REVIEW":
                    (review,) = _items(client, "reviews", admin, job_id=job)
                    assert review["reason_code"] == "missing_department_score"
                    detail = client.get(f"/api/v1/reviews/{review['id']}", headers=admin)
                    assert detail.json()["route"]["score"] is None
                else:
                    assert (
                        _db(
                            compose,
                            project,
                            """
SELECT state, error_code FROM processing_stages
WHERE job_id=:'job'::uuid AND name='classify';
""",
                            job,
                        )
                        == "FAILED|provider_invalid_output"
                    )
        finally:
            assert _post(
                client, f"/api/v1/routing-policies/{prior['id']}/activate", admin
            ).is_success


def test_review_withholds_summary_for_unsafe_sibling(ticket_stack):
    project, endpoint, compose = ticket_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, admin = _send(client, project, endpoint, "mixed_validation")
        _wait(compose, project, job, "NEEDS_REVIEW")
        (review,) = _items(client, "reviews", admin, job_id=job)
        detail = client.get(f"/api/v1/reviews/{review['id']}", headers=admin)
        assert detail.status_code == 200
        assert detail.json()["reason_code"] == "invalid_evidence"
        assert "summary" not in detail.json()
        assert (
            client.get(
                f"/api/v1/complaints/{review['complaint_id']}/evidence", headers=admin
            ).json()
            == []
        )
        assert (
            _db(
                compose,
                project,
                """
SELECT count(*) FILTER (WHERE r.approved AND r.summary IS NOT NULL),
       count(*) FILTER (WHERE NOT r.approved AND r.summary IS NULL),
       count(DISTINCT t.id)
FROM complaints c JOIN complaint_revisions r ON r.complaint_id=c.id
LEFT JOIN tickets t ON t.issue_id=c.issue_id WHERE c.job_id=:'job'::uuid;
""",
                job,
            )
            == "1|1|1"
        )
