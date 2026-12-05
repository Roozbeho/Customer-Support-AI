"""Explicitly selected by the isolated paid synthetic launcher."""

import json
import os
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest
from test_identity import _browser_token
from test_ticketing import _items, _post
from test_worker import _db, _until
from test_worker import worker_stack as worker_stack

pytestmark = [pytest.mark.integration, pytest.mark.e2e]


def test_real_synthetic_pipeline(worker_stack):
    project, endpoint, compose = worker_stack
    fixture = Path(os.environ["SUPPORT_LIVE_AI_FIXTURE"])
    browser_path = os.environ.get("SUPPORT_LIVE_AI_BROWSER_RESULT")
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        token = _browser_token(client, project, endpoint, "synthetic-admin")
        auth = {"Authorization": f"Bearer {token}"}
        if browser_path:
            registered = json.loads(Path(browser_path).read_text())
        else:
            with fixture.open("rb") as recording:
                response = client.post(
                    "/api/v1/calls",
                    headers={**auth, "Idempotency-Key": str(uuid4())},
                    data={"recorded_at": "2026-11-28T12:00:00Z"},
                    files={"audio": (fixture.name, recording, "audio/wav")},
                )
            assert response.status_code == 202
            registered = response.json()
    job, call = str(UUID(registered["job_id"])), str(UUID(registered["call_id"]))

    def state():
        return _db(
            compose, project, "SELECT state FROM processing_jobs WHERE id=:'job'::uuid;", job
        )

    _until(lambda: state() in {"NEEDS_REVIEW", "COMPLETED", "FAILED"}, timeout=270)
    assert state() == "NEEDS_REVIEW"
    result = _db(
        compose,
        project,
        """
WITH relevant AS (
    SELECT a.* FROM processing_artifacts a JOIN processing_stages s ON s.id=a.stage_id
    WHERE s.job_id=:'job'::uuid
)
SELECT j.pipeline_version,
       j.audio_sha256 = f.sha256,
       j.audio_sha256,
       (SELECT count(*) FROM relevant WHERE kind='gapgpt_reservation_0'),
       (SELECT count(*) FROM relevant WHERE kind='gapgpt_result_0'),
       (SELECT count(*) FROM relevant WHERE kind='summarize' AND NOT synthetic),
       (SELECT provenance #>> '{runtime,primary}' FROM relevant WHERE kind='classify'),
       (SELECT provenance #>> '{runtime,native,precision}' FROM relevant WHERE kind='classify'),
       (SELECT body->'proposals'->0->>'primary' FROM relevant WHERE kind='alignment'),
       (SELECT count(*) FROM human_reviews WHERE job_id=j.id),
       (SELECT count(*) FROM tickets k JOIN issues i ON i.id=k.issue_id WHERE i.call_id=j.call_id)
FROM processing_jobs j JOIN audio_files f ON f.id=j.audio_id WHERE j.id=:'job'::uuid;
""",
        job,
    )
    (
        version,
        source,
        digest,
        reserve,
        shared,
        summary,
        primary,
        precision,
        aligned,
        reviews,
        tickets,
    ) = result.split("|")
    assert (version, source, reserve, shared, summary) == ("real-v1", "t", "1", "1", "1")
    assert digest == os.environ["SUPPORT_GAPGPT_FIXTURE_SHA256"]
    assert (primary, precision, aligned, tickets) == (
        "logistics",
        "nf4_double_quant",
        "logistics",
        "0",
    )
    assert int(reviews) >= 1
    assert (
        _db(
            compose,
            project,
            """
WITH relevant AS (
    SELECT a.* FROM processing_artifacts a JOIN processing_stages s ON s.id=a.stage_id
    WHERE s.job_id=:'job'::uuid
)
SELECT t.language = 'fa' AND NOT t.synthetic AND char_length(t.original_text) > 0,
       a.provenance #>> '{runtime,input_class}' = 'approved_synthetic'
         AND a.provenance #>> '{runtime,disposition}' = 'speech'
         AND (a.provenance #>> '{runtime,load_seconds}')::float > 0
         AND (a.provenance #>> '{runtime,inference_seconds}')::float > 0
         AND jsonb_array_length(a.provenance #> '{runtime,timestamp_sources}') =
             (SELECT count(*) FROM transcript_segments WHERE transcript_id=t.id),
       (SELECT bool_and(speaker_role='unknown' AND confidence IS NULL AND start_ms >= 0
                        AND end_ms > start_ms AND end_ms <= t.duration_ms)
          FROM transcript_segments WHERE transcript_id=t.id),
       EXISTS (
           SELECT 1 FROM relevant r JOIN relevant o ON r.body->>'identity' = o.body->>'identity'
           WHERE r.kind='gapgpt_result_0' AND o.kind='gapgpt_reservation_0'
             AND r.body #>> '{projection,extraction,transcript_id}' = t.id::text
             AND r.body #>> '{projection,summary,transcript_id}' = t.id::text
       ),
       EXISTS (
           SELECT 1 FROM relevant saved JOIN relevant shared ON shared.kind='gapgpt_result_0'
           WHERE saved.kind='summarize'
             AND jsonb_array_length(saved.body->'highlights') > 0
             AND saved.body->'highlights' = shared.body #> '{projection,summary,highlights}'
             AND NOT EXISTS (
               SELECT 1 FROM jsonb_array_elements(saved.body->'highlights') highlight
               LEFT JOIN transcript_segments s
                 ON s.id::text = highlight #>> '{evidence,segment_id}' AND s.transcript_id=t.id
               WHERE substring(s.original_text from (highlight #>> '{evidence,start}')::int + 1
                               for (highlight #>> '{evidence,end}')::int
                                 - (highlight #>> '{evidence,start}')::int)
                     IS DISTINCT FROM highlight->>'text'
             )
       )
FROM transcripts t JOIN relevant a ON a.id=t.artifact_id
WHERE t.job_id=:'job'::uuid;
""",
            job,
        )
        == "t|t|t|t|t"
    )
    assert (
        _db(
            compose,
            project,
            """
SELECT count(DISTINCT c.id),
       bool_and(s.transcript_id = c.transcript_id AND e.start_offset >= 0
                AND e.end_offset <= char_length(s.original_text)),
       bool_or(strpos(substring(s.original_text from e.start_offset + 1
                                for e.end_offset - e.start_offset), r.summary) > 0)
FROM complaints c JOIN complaint_revisions r ON r.complaint_id = c.id
JOIN complaint_evidence e ON e.revision_id = r.id
JOIN transcript_segments s ON s.id = e.segment_id
WHERE c.job_id = :'job'::uuid AND r.revision = 1;
""",
            job,
        )
        == "1|t|t"
    )

    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        predictions = client.get(
            f"/api/v1/calls/{call}/predictions", params={"job_id": job}, headers=auth
        )
        assert predictions.status_code == 200
        assert predictions.json()["summary_status"] == "available"
        summary_view = predictions.json()["summary"]
        assert summary_view["highlights"]
        assert summary_view["prompt_version"] == "persian-extractive-v3"
        if browser_path:
            assert summary_view["highlights"] == registered["highlights"]
        assert (
            client.get(
                f"/api/v1/calls/{uuid4()}/predictions", params={"job_id": job}, headers=auth
            ).status_code
            == 404
        )
        (review,) = [
            item
            for item in _items(client, "reviews", auth, job_id=job)
            if item["complaint_id"] is not None
        ]
        approved = _post(
            client,
            f"/api/v1/reviews/{review['id']}/approve",
            auth,
            {
                "expected_version": review["version"],
                "reason": "Verified synthetic delivery evidence",
            },
        )
        assert approved.status_code == 200
        (ticket,) = _items(client, "tickets", auth, call_id=call)
        assert ticket["state"] == "OPEN"
    _until(lambda: state() == "COMPLETED", timeout=30)
    assert (
        _db(
            compose,
            project,
            """
SELECT first.summary <> '' AND current.summary = first.summary
FROM complaints c JOIN complaint_revisions first ON first.complaint_id=c.id AND first.revision=1
JOIN complaint_revisions current ON current.complaint_id=c.id AND current.revision=2
WHERE c.job_id=:'job'::uuid;
""",
            job,
        )
        == "t"
    )
