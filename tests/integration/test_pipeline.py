import os
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from test_worker import _db, _send, _until
from test_worker import worker_stack as worker_stack

pytestmark = [pytest.mark.m10, pytest.mark.integration]


@pytest.mark.parametrize(
    ("scenario", "first"),
    [
        ("m10_classify_lag", "extract"),
        ("m10_extract_lag", "classify"),
        ("m10_summary_lag", None),
        ("multiple_complaints", None),
    ],
)
@pytest.mark.e12
@pytest.mark.e2e
def test_live_branch_join_has_one_original_and_one_aggregation(worker_stack, scenario, first):
    project, endpoint, compose = worker_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, _ = _send(client, project, endpoint, scenario)
    if first:
        _until(
            lambda: (
                _db(
                    compose,
                    project,
                    """
SELECT EXISTS (
    SELECT 1 FROM processing_stages s
    WHERE s.job_id=:'job'::uuid AND s.name='route' AND s.state='PENDING'
) AND EXISTS (
    SELECT 1 FROM processing_stages s
    WHERE s.job_id=:'job'::uuid AND s.name IN ('classify','extract') AND s.state='SUCCEEDED'
);
""",
                    job,
                )
                == "t"
            )
        )
    if scenario == "m10_summary_lag":
        _until(
            lambda: (
                _db(
                    compose,
                    project,
                    """
SELECT (SELECT state FROM processing_stages WHERE job_id=:'job'::uuid AND name='route'),
       (SELECT state FROM processing_stages WHERE job_id=:'job'::uuid AND name='summarize');
""",
                    job,
                )
                == "PENDING|RUNNING"
            )
        )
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
            == "SUCCEEDED"
        )
    )
    result = _db(
        compose,
        project,
        """
SELECT (SELECT count(*) FROM transcripts WHERE job_id=:'job'::uuid),
       (SELECT count(*) FROM model_predictions WHERE job_id=:'job'::uuid),
       (SELECT count(*) FROM outbox_events e JOIN processing_stages s ON s.id=e.stage_id
        WHERE s.job_id=:'job'::uuid AND s.name='route'),
       (SELECT count(*) FROM processing_artifacts a JOIN processing_stages s ON s.id=a.stage_id
        WHERE s.job_id=:'job'::uuid AND s.name='route'
          AND a.kind IN ('aggregation','alignment','validation'));
""",
        job,
    )
    assert result == "1|1|1|3"
    if first:
        observed = _db(
            compose,
            project,
            """
SELECT s.name FROM stage_attempts a JOIN processing_stages s ON s.id=a.stage_id
WHERE s.job_id=:'job'::uuid AND s.name IN ('classify','extract')
ORDER BY a.finished_at LIMIT 1;
""",
            job,
        )
        assert observed == first
        assert (
            _db(
                compose,
                project,
                """
SELECT max(a.created_at) < min(a.finished_at)
FROM stage_attempts a JOIN processing_stages s ON s.id=a.stage_id
WHERE s.job_id=:'job'::uuid AND s.name IN ('classify','extract');
""",
                job,
            )
            == "t"
        )


@pytest.mark.parametrize("scenario", ["transient_failure", "m10_summary_retry"])
@pytest.mark.e13
@pytest.mark.resilience
def test_transient_branch_retry_keeps_successful_asr(worker_stack, scenario):
    project, endpoint, compose = worker_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, _ = _send(client, project, endpoint, scenario)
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
            == "SUCCEEDED"
        ),
        timeout=30,
    )
    assert (
        _db(
            compose,
            project,
            """
SELECT count(*), sum(attempt_count), max(attempt_count) FROM processing_stages
WHERE job_id=:'job'::uuid AND name IN ('transcribe','classify','extract','summarize');
""",
            job,
        )
        == "4|5|2"
    )


@pytest.mark.parametrize(
    ("scenario", "state", "route"),
    [
        pytest.param(
            "permanent_failure", "FAILED", "SKIPPED", marks=(pytest.mark.e10, pytest.mark.e2e)
        ),
        ("no_complaint", "COMPLETED", "SUCCEEDED"),
    ],
)
def test_failed_branch_never_routes_and_empty_extraction_skips_summary(
    worker_stack, scenario, state, route
):
    project, endpoint, compose = worker_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, _ = _send(client, project, endpoint, scenario)
    _until(
        lambda: (
            _db(
                compose,
                project,
                """
SELECT state FROM processing_jobs WHERE id=:'job'::uuid;
""",
                job,
            )
            == state
        )
    )
    assert (
        _db(
            compose,
            project,
            """
SELECT state FROM processing_stages WHERE job_id=:'job'::uuid AND name='route';
""",
            job,
        )
        == route
    )
    if scenario == "no_complaint":
        assert (
            _db(
                compose,
                project,
                """
SELECT state, error_code FROM processing_stages WHERE job_id=:'job'::uuid AND name='summarize';
""",
                job,
            )
            == "SKIPPED|no_complaints"
        )


def test_pipeline_resumes_summary_after_text_worker_restart(worker_stack):
    project, endpoint, compose = worker_stack
    assert os.environ.get("SUPPORT_M02_ALLOW_FAULTS") == "1"
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, _ = _send(client, project, endpoint, "m10_summary_lag")
    _until(
        lambda: (
            _db(
                compose,
                project,
                """
SELECT state FROM processing_stages WHERE job_id=:'job'::uuid AND name='summarize';
""",
                job,
            )
            == "RUNNING"
        )
    )
    original = _db(compose, project, "SELECT id FROM transcripts WHERE job_id=:'job'::uuid;", job)
    compose("kill", "-s", "SIGKILL", "worker-text")
    try:
        _db(
            compose,
            project,
            """
UPDATE processing_stages SET lease_expires_at=clock_timestamp() - interval '1 sec'
WHERE job_id=:'job'::uuid AND name='summarize' AND state='RUNNING';
""",
            job,
        )
    finally:
        compose("up", "-d", "--wait", "worker-text")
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
            == "SUCCEEDED"
        )
    )
    assert (
        _db(
            compose,
            project,
            """
SELECT t.id, (SELECT attempt_count FROM processing_stages
               WHERE job_id=t.job_id AND name='summarize')
FROM transcripts t WHERE t.job_id=:'job'::uuid;
""",
            job,
        )
        == f"{original}|2"
    )


def test_summary_wording_does_not_change_classification_or_route(worker_stack):
    project, endpoint, compose = worker_stack
    observed = []
    for scenario in ("single_logistics", "duplicate_result"):
        with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
            job, _ = _send(client, project, endpoint, scenario)
        _until(
            lambda job=job: (
                _db(
                    compose,
                    project,
                    """
SELECT state FROM processing_stages WHERE job_id=:'job'::uuid AND name='route';
""",
                    job,
                )
                == "SUCCEEDED"
            )
        )
        observed.append(
            _db(
                compose,
                project,
                """
SELECT a.kind,
    CASE a.kind
    WHEN 'summarize' THEN a.body->'items'->0->>'text'
    WHEN 'classify' THEN (a.body->'scores')::text
    ELSE ((a.body->'proposals'->0) - 'candidate'::text)::text END
FROM processing_artifacts a JOIN processing_stages s ON s.id=a.stage_id
WHERE s.job_id=:'job'::uuid AND a.kind IN ('summarize','classify','alignment')
ORDER BY a.kind;
""",
                job,
            ).splitlines()
        )
    assert observed[0][:2] == observed[1][:2]
    assert observed[0][2] != observed[1][2]


@pytest.mark.e12
@pytest.mark.e2e
def test_both_live_completions_contend_for_one_join(worker_stack):
    assert os.environ.get("SUPPORT_M02_ALLOW_FAULTS") == "1"
    project, endpoint, compose = worker_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, _ = _send(client, project, endpoint, "m13_finish_race")

    def state():
        return _db(
            compose,
            project,
            """
SELECT count(*) FROM processing_stages WHERE job_id=:'job'::uuid
AND name IN ('classify','extract') AND state='RUNNING';
""",
            job,
        )

    _until(lambda: state() == "2")
    with ThreadPoolExecutor(max_workers=1) as pool:
        lock = pool.submit(
            _db,
            compose,
            project,
            """
BEGIN;
SELECT id FROM processing_jobs WHERE id=:'job'::uuid FOR UPDATE;
SELECT pg_sleep(8);
COMMIT;
""",
            job,
        )
        _until(
            lambda: (
                _db(
                    compose,
                    project,
                    """
SELECT count(*) FROM pg_stat_activity
WHERE wait_event_type='Lock' AND query LIKE 'SELECT processing_jobs.state%'
  AND query LIKE '%FOR UPDATE%';
""",
                    job,
                )
                == "2"
            ),
            timeout=8,
        )
        assert (
            _db(
                compose,
                project,
                """
SELECT state FROM processing_stages WHERE job_id=:'job'::uuid AND name='route';
""",
                job,
            )
            == "PENDING"
        )
        lock.result(timeout=12)

    _until(
        lambda: (
            _db(
                compose,
                project,
                "SELECT state FROM processing_stages WHERE job_id=:'job'::uuid AND name='route';",
                job,
            )
            == "SUCCEEDED"
        )
    )
    assert (
        _db(
            compose,
            project,
            """
SELECT count(*) FROM outbox_events e JOIN processing_stages s ON s.id=e.stage_id
WHERE s.job_id=:'job'::uuid AND s.name='route';
""",
            job,
        )
        == "1"
    )


def test_review_rejects_inconsistent_asr_before_fanout(worker_stack):
    project, endpoint, compose = worker_stack
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, _ = _send(client, project, endpoint, "review_invalid_transcript")
    _until(
        lambda: (
            _db(
                compose,
                project,
                """
SELECT state FROM processing_jobs WHERE id=:'job'::uuid;
""",
                job,
            )
            == "FAILED"
        )
    )
    assert (
        _db(
            compose,
            project,
            """
SELECT
 (SELECT error_code FROM processing_stages WHERE job_id=:'job'::uuid AND name='transcribe'),
 (SELECT count(*) FROM transcripts WHERE job_id=:'job'::uuid),
 (SELECT count(*) FROM outbox_events e JOIN processing_stages s ON s.id=e.stage_id
  WHERE s.job_id=:'job'::uuid AND s.name IN ('classify','extract'));
""",
            job,
        )
        == "provider_invalid_output|0|0"
    )
