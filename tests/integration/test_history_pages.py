"""Live edge and PostgreSQL coverage for bounded history and legacy projections."""

from datetime import datetime
from time import sleep
from uuid import uuid4

import httpx
import pytest
from test_ticketing import _auth, _items, _wait
from test_ticketing import ticket_stack as ticket_stack
from test_worker import _db, _send
from test_worker import worker_stack as worker_stack

pytestmark = pytest.mark.integration


def seed_segments(compose, project, job):
    _db(
        compose,
        project,
        """
INSERT INTO transcript_segments(transcript_id, ordinal, start_ms, end_ms, original_text)
SELECT t.id, n + coalesce(
    (SELECT max(ordinal) FROM transcript_segments WHERE transcript_id=t.id), -1
), 200, 300, 'آ🙂ب - page segment ' || n
FROM transcripts t CROSS JOIN generate_series(1, 105) n
WHERE t.job_id=:'job'::uuid;
""",
        job,
    )


def _get(client, path, auth, params=None):
    response = client.get(path, headers=auth, params=params)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "private, no-store"
    return response.json()


def _traverse(client, path, auth, expected, params=None):
    filters = params or {}
    default = _get(client, path, auth, filters)
    assert default["items"] == expected[:25]
    assert bool(default["next_cursor"]) == (len(expected) > 25)
    capped = _get(client, path, auth, {**filters, "limit": 100})
    assert capped["items"] == expected[:100]
    for limit in (0, 101, "bad"):
        assert client.get(path, headers=auth, params={**filters, "limit": limit}).status_code == 422
    for cursor in ("bad", "x" * 513):
        assert (
            client.get(path, headers=auth, params={**filters, "cursor": cursor}).status_code == 422
        )
    # Choose an exact multiple whenever the fixture cardinality permits it.
    step = len(expected) // 2 if len(expected) > 1 and len(expected) % 2 == 0 else 25
    items, cursor = [], None
    for _ in range((len(expected) + step - 1) // step or 1):
        query = {**filters, "limit": step}
        if cursor:
            query["cursor"] = cursor
        page = _get(client, path, auth, query)
        items.extend(page["items"])
        cursor = page["next_cursor"]
    assert items == expected
    assert cursor is None
    assert len({item["id"] for item in items}) == len(items)
    return (
        default["next_cursor"] or (_get(client, path, auth, {**filters, "limit": 1})["next_cursor"])
    )


def test_history_pages_match_legacy_and_bind_position_to_parent_scope(ticket_stack):
    project, endpoint, compose = ticket_stack
    # Stay below the real Nginx 15 requests/second verification edge limit.
    with httpx.Client(
        base_url=endpoint,
        timeout=15,
        trust_env=False,
        event_hooks={"request": [lambda _: sleep(0.075)]},
    ) as client:
        job, auth = _send(client, project, endpoint, "mixed_validation")
        _wait(compose, project, job, "NEEDS_REVIEW")
        call = _get(client, f"/api/v1/jobs/{job}", auth)["call_id"]
        (ticket,) = _items(client, "tickets", auth, call_id=call)
        (review,) = _items(client, "reviews", auth, job_id=job)
        complaint = next(
            item for item in _items(client, "complaints", auth, job_id=job) if item["issue_id"]
        )
        seed_segments(compose, project, job)
        sql = """
UPDATE processing_artifacts a
SET provenance=jsonb_set(provenance, '{runtime}',
    '{"device":"cuda","precision":"float16","inference_seconds":2.5,
      "timestamp_sources":["whisper_timestamp","window_bound"]}'::jsonb)
FROM transcripts t
WHERE t.artifact_id=a.id AND t.job_id=:'job'::uuid;
CREATE TEMP TABLE subjects AS
SELECT c.*, t.id AS ticket_id, h.id AS review_id, d.department_id
FROM complaints c JOIN tickets t ON t.issue_id=c.issue_id
JOIN human_reviews h ON h.job_id=c.job_id
JOIN department_assignments d ON d.issue_id=c.issue_id AND d.role='PRIMARY'
WHERE c.job_id=:'job'::uuid;
INSERT INTO ticket_status_history(ticket_id, action, previous_state, state, reason, created_at)
SELECT ticket_id, 'synthetic', NULL, 'OPEN', 'paging', '2026-12-01T10:00:00Z'
FROM subjects CROSS JOIN generate_series(1, 105);
INSERT INTO review_actions(review_id, actor_id, action, reason, created_at)
SELECT s.review_id, u.id, 'assign', 'paging', '2026-12-01T10:00:00Z'
FROM subjects s CROSS JOIN (SELECT id FROM users WHERE active LIMIT 1) u
CROSS JOIN generate_series(1, 106);
WITH added AS (
    INSERT INTO complaint_revisions(
        complaint_id, transcript_id, revision, title, resolution, approved
    )
    SELECT id, transcript_id, n, 'عنوان آزمایشی ' || n, 'unresolved', true
    FROM subjects CROSS JOIN generate_series(2, 106) n
    RETURNING *
)
INSERT INTO complaint_evidence(revision_id, transcript_id, segment_id, start_offset,end_offset)
SELECT a.id, a.transcript_id, seg.id,
       CASE WHEN a.revision=106 THEN NULL ELSE 1 END,
       CASE WHEN a.revision=106 THEN NULL ELSE 3 END
FROM added a JOIN transcript_segments seg ON seg.transcript_id=a.transcript_id
WHERE seg.original_text='آ🙂ب - page segment 105';
WITH added AS (
    INSERT INTO complaints(call_id, job_id, transcript_id, extraction_id, issue_id, created_at)
    SELECT call_id, job_id, transcript_id, gen_random_uuid(), issue_id, '2026-12-01T10:00:00Z'
    FROM subjects CROSS JOIN generate_series(1, 105)
    RETURNING *
)
INSERT INTO complaint_revisions(complaint_id, transcript_id, revision, title, resolution, approved)
SELECT id, transcript_id, 1, 'مرتبط', 'unresolved', true FROM added;
WITH new_issues AS (
    INSERT INTO issues(call_id) SELECT call_id FROM subjects CROSS JOIN generate_series(1, 105)
    RETURNING *
), new_tickets AS (
    INSERT INTO tickets(issue_id, priority, state) SELECT id, 2, 'OPEN' FROM new_issues
    RETURNING *
)
INSERT INTO department_assignments(issue_id, department_id, complaint_id, role)
SELECT nt.issue_id, s.department_id, s.id, 'PRIMARY' FROM new_tickets nt CROSS JOIN subjects s;
"""
        _db(compose, project, sql, job)
        auth = _auth(client, project, endpoint)
        ticket_path = f"/api/v1/tickets/{ticket['id']}"
        review_path = f"/api/v1/reviews/{review['id']}"
        revision_path = f"/api/v1/complaints/{complaint['id']}/revisions"
        transcript_path = f"/api/v1/calls/{call}/transcripts"
        legacy = _get(client, f"{ticket_path}/history", auth)
        assert len(legacy) >= 106
        assert set(legacy[0]) == {
            "id",
            "action",
            "previous_state",
            "state",
            "created_at",
            "actor_id",
            "reason",
            "details",
        }
        # The legacy dict encoder and typed response may spell UTC differently.
        history_page = f"{ticket_path}/history/page"
        example = _get(client, history_page, auth, {"limit": 1})["items"][0]
        if example["created_at"].endswith("Z"):
            for event in legacy:
                event["created_at"] = (
                    datetime.fromisoformat(event["created_at"]).isoformat().replace("+00:00", "Z")
                )
        ticket_cursor = _traverse(client, history_page, auth, legacy)
        workspace = _get(client, f"{ticket_path}/workspace", auth)
        _traverse(
            client,
            f"{ticket_path}/complaints",
            auth,
            [{"id": item} for item in workspace["related_complaints"]],
        )
        compact = _get(
            client, f"{ticket_path}/workspace", auth, {"include_related_complaints": "false"}
        )
        assert compact == {**workspace, "related_complaints": []}

        review = _get(client, f"{review_path}/workspace", auth)
        assert len(review["issues"]) == 106
        assert len(review["history"]) >= 106
        for route, key in (("history", "history"), ("eligible-issues", "issues")):
            _traverse(client, f"{review_path}/{route}", auth, review[key])
        flags = {"include_history": "false", "include_issues": "false"}
        assert _get(client, f"{review_path}/workspace", auth, flags) == {
            **review,
            "history": [],
            "issues": [],
        }

        revisions = _get(client, revision_path, auth)
        assert len(revisions) == 106
        assert revisions[-2]["evidence"][0]["text"] == "🙂ب"
        legacy_excerpt = revisions[-1]["evidence"][0]
        assert legacy_excerpt["start_offset"] is legacy_excerpt["end_offset"] is None
        newest_cursor = _traverse(
            client, revision_path + "/page", auth, revisions[::-1], {"sort": "newest"}
        )
        _traverse(client, revision_path + "/page", auth, revisions)
        assert (
            client.get(
                revision_path + "/page", headers=auth, params={"cursor": newest_cursor}
            ).status_code
            == 422
        )

        (original,) = _get(client, transcript_path, auth)
        (selected,) = _get(client, transcript_path, auth, {"job_id": job})
        assert selected["original_text"] == original["original_text"]
        assert original["segments"][-1]["speaker"] is None
        segment_cursor = _traverse(
            client,
            transcript_path + "/segments",
            auth,
            selected["segments"],
            {"job_id": job},
        )
        target = legacy_excerpt["segment_id"]
        exact = _get(
            client, transcript_path + "/segments", auth, {"job_id": job, "start_segment_id": target}
        )
        assert exact["items"] == [selected["segments"][-1]]
        assert exact["next_cursor"] is None
        assert selected["segments"][0]["time_source"] == "whisper_timestamp"
        assert selected["segments"][1]["time_source"] == "window_bound"
        assert exact["transcript"]["artifact"]["runtime"] == {
            "device": "cuda",
            "precision": "float16",
            "inference_seconds": 2.5,
        }
        assert "original_text" not in exact["transcript"]
        for params, status in (
            ({"job_id": job, "start_segment_id": str(uuid4())}, 404),
            ({"job_id": str(uuid4()), "cursor": segment_cursor}, 404),
            ({"job_id": job, "cursor": segment_cursor, "start_segment_id": target}, 422),
        ):
            assert (
                client.get(transcript_path + "/segments", headers=auth, params=params).status_code
                == status
            )
        assert (
            client.get(
                f"{review_path}/history", headers=auth, params={"cursor": ticket_cursor}
            ).status_code
            == 422
        )
        assert (
            client.get(f"/api/v1/tickets/{uuid4()}/history/page", headers=auth).status_code == 404
        )

        sql = """
SELECT count(*) FROM audit_logs
WHERE resource_id=(SELECT call_id FROM processing_jobs WHERE id=:'job'::uuid)
AND action='transcript.read' AND correlation_id IS NOT NULL;
"""
        assert int(_db(compose, project, sql, job)) >= 8
        plan = _db(
            compose,
            project,
            """
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at FROM ticket_status_history
WHERE ticket_id=(SELECT t.id FROM tickets t JOIN complaints c ON c.issue_id=t.issue_id
WHERE c.job_id=:'job'::uuid LIMIT 1)
ORDER BY created_at,id LIMIT 26;
""",
            job,
        )
        print(plan)
        assert "Limit" in plan and "Buffers:" in plan


def test_directory_continues_after_one_hundred_records(ticket_stack):
    project, endpoint, compose = ticket_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        auth = _auth(client, project, endpoint)
        _db(
            compose,
            project,
            """
INSERT INTO departments(code, name, description, responsibilities, routing_instructions, active,
                        created_at)
SELECT 'paging_directory_' || n, 'Synthetic paging ' || n, '', '', '', false, '2020-01-01Z'
FROM generate_series(1, 105) n;
""",
            uuid4(),
        )
        first = _get(client, "/api/v1/departments", auth, {"active": "false", "limit": 100})
        second = _get(
            client,
            "/api/v1/departments",
            auth,
            {
                "active": "false",
                "limit": 100,
                "cursor": first["next_cursor"],
            },
        )
        records = first["items"] + second["items"]
        assert len(first["items"]) == 100
        assert second["next_cursor"] is None
        assert len({row["id"] for row in records}) == len(records)
        assert sum(row["code"].startswith("paging_directory_") for row in records) == 105
