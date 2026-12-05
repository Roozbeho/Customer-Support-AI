import httpx
import pytest
from test_worker import _db, _send, _until

pytestmark = pytest.mark.integration

RACE = r"""
import asyncio
import json
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4

import httpx
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from support_ai.events import StageEvent
from support_ai.gapgpt import MODEL, Client, GatewayError, projection
from support_ai.gapgpt_state import Ledger, assert_dispatch_authority, record_result, reserve
from support_ai.local_ml.asr_contract import RealTranscript
from support_ai.persistence.database import sync_engine
from support_ai.persistence.schema_v1 import (
    human_reviews, outbox_events, processing_jobs, processing_stages, transcript_segments,
)
from support_ai.pipeline import persist, run_stage
from support_ai.providers import CallHighlight, Decision, Evidence, Outcome, Provenance, Segment
from support_ai.real_pipeline import Runtime
from support_ai.runs import start_run
from support_ai.settings import Settings
from support_ai.workflow import _time, claim_stage, finish, schedule

engine = sync_engine(Settings())
baseline = UUID(os.environ["PART2_TEST_JOB"])
scenario = os.environ.get("PART2_SUMMARY_SCENARIO", "no_speech")
customer = scenario == "customer"
with Session(engine) as session, session.begin():
    prior = session.execute(select(processing_jobs).where(
        processing_jobs.c.id == baseline)).one()
    session.execute(update(processing_jobs).where(
        processing_jobs.c.id == baseline).values(state="CANCELLED"))
    new_job = start_run(
        session, call_id=prior.call_id, audio_id=prior.audio_id, audio_sha256=prior.audio_sha256,
        policy_id=prior.policy_id, correlation_id=prior.correlation_id,
        now=_time(session.connection()),
        run_number=prior.run_number + 1, parent_job_id=prior.id, mock=False,
        gapgpt_customer_export=customer,
    )
    stage = session.execute(select(processing_stages).where(
        processing_stages.c.job_id == new_job, processing_stages.c.name == "transcribe")).one()
    schedule(session.connection(), job_id=new_job, call_id=prior.call_id, stage_id=stage.id,
        name="transcribe", generation=1, correlation_id=prior.correlation_id,
        now=_time(session.connection()))
    body = session.scalar(
        select(outbox_events.c.envelope).where(outbox_events.c.stage_id == stage.id)
    )
transcription = claim_stage(engine, StageEvent.model_validate(body), "audio")
assert transcription is not None
spoken = scenario != "no_speech"
highlight = "تماس برای تأیید تحویل بود."
text = highlight + " شمارهٔ ساختگی ۰۹۱۲۳۴۵۶۷۸۹." if customer else highlight
segment = Segment(id=uuid4(), start_ms=0, end_ms=100, role="unknown", text=text)
original = RealTranscript(
    id=uuid4(), call_id=prior.call_id, run_id=new_job, audio_id=prior.audio_id,
    duration_ms=100, full_text=text if spoken else "", segments=(segment,) if spoken else (),
    disposition="speech" if spoken else "no_speech",
    provenance=Provenance(
        provider="test", model="test", model_version="test", synthetic=False, contract_version="2",
    ),
)
assert finish(
    engine, transcription, original.model_dump(mode="json"), project=persist,
) == "succeeded"

def branch(name, queue):
    with engine.connect() as db:
        body = db.scalar(select(outbox_events.c.envelope).join(
            processing_stages, processing_stages.c.id == outbox_events.c.stage_id
        ).where(processing_stages.c.job_id == new_job, processing_stages.c.name == name))
    claimed = claim_stage(engine, StageEvent.model_validate(body), queue)
    assert claimed is not None
    return claimed

lease = branch("extract", "text")
result = projection(original, "complete")
if scenario == "no_complaint":
    highlights = (
        CallHighlight(text=text, evidence=Evidence(segment_id=segment.id, start=0, end=len(text))),
    )
    result.summary = result.summary.model_copy(update={"highlights": highlights})
if not customer:
    with TemporaryDirectory() as folder:
        path = Path(folder) / "ledger"
        path.touch(mode=0o600)
        def try_reserve(_):
            try:
                return reserve(engine, lease, 0, "fixture-identity", Ledger(path))
            except GatewayError as error:
                return error.code
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(try_reserve, range(2)))
        assert outcomes.count(1) == 1 and outcomes.count("gapgpt_attempt_already_reserved") == 1
        assert len(path.read_text().splitlines()) == 1
        try:
            record_result(engine, replace(lease, token=uuid4()), 0, "fixture-identity", 1, result)
        except GatewayError as error:
            assert error.code == "gapgpt_fence_lost"
        else:
            raise AssertionError("stale owner saved a paid result")
        try:
            assert_dispatch_authority(engine, replace(lease, token=uuid4()))
        except GatewayError as error:
            assert error.code == "gapgpt_fence_lost"
        else:
            raise AssertionError("stale owner authorized for dispatch")
        assert_dispatch_authority(engine, lease)
        record_result(engine, lease, 0, "fixture-identity", 1, result)
        assert reserve(engine, lease, 0, "fixture-identity", Ledger(path)) == result
        assert len(path.read_text().splitlines()) == 1
from support_ai import real_pipeline

def forbidden(*args, **kwargs):
    raise AssertionError("silence dispatched a model or an export")

real_pipeline.call = real_pipeline.Client = forbidden
runtime = Runtime(Settings())
if customer:
    sent = []
    async def send(request):
        payload = json.loads(request.content)
        sent.append(json.loads(payload["messages"][1]["content"]))
        return httpx.Response(200, json={"model": MODEL, "choices": [{
            "finish_reason": "stop", "message": {"content": json.dumps({
                "uncertain": False, "complaints": [],
                "highlights": [{"id": "s0", "quote": highlight}],
            })},
        }]})
    runtime.settings = runtime.settings.model_copy(update={
        "gapgpt_customer_export": True, "gapgpt_api_key_file": "/unused",
        "gapgpt_proxy": "http://gapgpt-proxy:8080",
    })
    runtime.client = Client("test-key", transport=httpx.MockTransport(send))
    runtime.loop = asyncio.Runner()
if spoken:
    runtime.classify = lambda *args: (
        Decision(
            transcript_id=original.id, policy_version=prior.policy_id, outcome=Outcome.NO_COMPLAINT,
            kind="explicit", provenance=original.provenance,
        ),
        None,
        None,
    )
if scenario == "no_complaint":
    runtime.extract = lambda *args: result
elif scenario == "incomplete":
    runtime.extract = lambda *args: projection(original, "incomplete", code="gapgpt_invalid_schema")
classifier = branch("classify", "routing")
pending_stages = (lease, classifier)
if customer:
    def run(pending):
        return run_stage(engine, None, pending, test_faults=False, runtime=runtime)
    extracted = run(lease)
    assert run(lease)["items"] == extracted["items"]
    assert sent == [[{"id": "s0", "text": text}]]
    assert finish(engine, lease, extracted, project=persist) == "succeeded"
    summary = branch("summarize", "text")
    assert finish(engine, summary, run(summary), project=persist) == "succeeded"
    with engine.connect() as db:
        assert db.scalar(select(processing_stages.c.state).where(
            processing_stages.c.id == classifier.event.stage_id)) == "RUNNING"
    runtime.close()
    pending_stages = (classifier,)
if os.environ["PART2_FIRST"] == "classify":
    pending_stages = tuple(reversed(pending_stages))
for pending in pending_stages:
    assert finish(
        engine, pending, run_stage(engine, None, pending, test_faults=False, runtime=runtime),
        project=persist,
    ) == "succeeded"
if scenario == "no_complaint":
    summarization = branch("summarize", "text")
    assert finish(
        engine, summarization,
        run_stage(engine, None, summarization, test_faults=False, runtime=runtime),
        project=persist,
    ) == "succeeded"
routing = branch("route", "routing")
assert finish(
    engine, routing, run_stage(engine, None, routing, test_faults=False, runtime=runtime),
    project=persist,
) == "succeeded"
with engine.connect() as db:
    reason = {
        "no_speech": "no_speech", "no_complaint": None, "withheld": "extraction_withheld",
        "incomplete": "extraction_incomplete", "customer": None,
    }[scenario]
    assert db.scalar(select(processing_jobs.c.state).where(
        processing_jobs.c.id == new_job)) == ("NEEDS_REVIEW" if reason else "COMPLETED")
    assert db.scalar(select(human_reviews.c.reason_code).where(
        human_reviews.c.job_id == new_job)) == reason
    assert db.scalar(select(func.count()).select_from(transcript_segments).where(
        transcript_segments.c.transcript_id == original.id)) == int(spoken)
print("One durable reservation, rejected stale owner, and shared response reuse.")
if not spoken:
    print("No-speech routing used a call-level review without local or external provider calls.")
print(new_job, prior.call_id)
"""


@pytest.mark.parametrize(
    ("first", "scenario", "status"),
    [
        ("extract", "no_speech", "no_speech"),
        ("classify", "no_speech", "no_speech"),
        ("extract", "no_complaint", "available"),
        ("classify", "withheld", "withheld"),
        ("extract", "incomplete", "failed"),
        ("extract", "customer", "available"),
    ],
)
def test_postgres_paid_reservation_race_and_result_reuse(infra, first, scenario, status):
    from test_identity import _browser_token

    project, endpoint, compose = infra
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, _ = _send(client, project, endpoint, "single_logistics")
    output = compose(
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "-e",
        "PART2_TEST_JOB",
        "-e",
        "PART2_FIRST",
        "-e",
        "PART2_SUMMARY_SCENARIO",
        "api",
        "python",
        "-",
        source=RACE,
        variables={
            "PART2_TEST_JOB": job,
            "PART2_FIRST": first,
            "PART2_SUMMARY_SCENARIO": scenario,
        },
    )
    assert "One durable reservation, rejected stale owner, and shared response reuse." in output
    if scenario == "no_speech":
        assert "No-speech routing used a call-level review" in output
    real_job, call = output.strip().splitlines()[-1].split()
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        token = _browser_token(client, project, endpoint, "synthetic-admin")
        auth = {"Authorization": f"Bearer {token}"}
        path = f"/api/v1/calls/{call}/predictions"
        result = client.get(path, params={"job_id": real_job}, headers=auth)
        assert result.status_code == 200
        assert result.json()["summary_status"] == status
        if status == "available":
            assert result.json()["summary"]["highlights"] == ["تماس برای تأیید تحویل بود."]
        else:
            assert result.json()["summary"] is None
        historical = client.get(path, params={"job_id": job}, headers=auth)
        assert historical.status_code == 200
        assert historical.json()["summary"] is None


CREATE_REAL_RUN = RACE[: RACE.index("    stage = session.execute(")] + "\nprint(new_job)"
STAND_IN_WORKER = """
from support_ai import real_pipeline, worker
from support_ai.local_ml.asr_contract import AsrOutput

def silence(*args, **kwargs):
    return AsrOutput(
        segments=(), disposition="no_speech", device="cpu", precision="fp32",
        load_seconds=0.0, inference_seconds=0.0, peak_allocated_bytes=None, peak_reserved_bytes=None
    )

def forbid(*args, **kwargs):
    raise AssertionError("silent fixture attempted a model call or external dispatch")

real_pipeline.transcribe = silence
real_pipeline.call = real_pipeline.Client = forbid
worker.main()
"""


def test_real_silence_prefork_outbox_to_call_review(infra):
    import subprocess

    project, endpoint, compose = infra
    compose("stop", "publisher", "worker-audio", "worker-text", "worker-routing")
    with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
        job, auth = _send(client, project, endpoint, "single_logistics")
    real_job = compose(
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "-e",
        "PART2_TEST_JOB",
        "api",
        "python",
        "-",
        source=CREATE_REAL_RUN,
        variables={"PART2_TEST_JOB": job},
    ).strip()
    compose("up", "-d", "publisher")
    started = []
    try:
        for queue in ("audio", "text", "routing"):
            name = f"{project}-part2-silence-{queue}"
            compose(
                "run",
                "-d",
                "--rm",
                "--no-deps",
                "--name",
                name,
                "-e",
                "SUPPORT_AI_MOCK_PROVIDERS=false",
                "-e",
                "SUPPORT_AI_ML_SOCKET=/tmp/part2-stand-in.sock",
                "-e",
                "SUPPORT_AI_TEST_FAULTS=false",
                f"worker-{queue}",
                "python",
                "-c",
                STAND_IN_WORKER,
                "--queue",
                queue,
                "--concurrency",
                "1",
            )
            started.append(name)
        _until(
            lambda: (
                _db(
                    compose,
                    project,
                    "SELECT state FROM processing_jobs WHERE id=:'job'::uuid;",
                    real_job,
                )
                == "NEEDS_REVIEW"
            ),
            timeout=45,
        )
        assert (
            _db(
                compose,
                project,
                """
SELECT count(*) FILTER (WHERE s.name IN ('transcribe','classify','extract','route')
                        AND s.state='SUCCEEDED'),
       (SELECT count(*) FROM human_reviews WHERE job_id=:'job'::uuid AND reason_code='no_speech'),
       (SELECT count(*) FROM processing_artifacts a JOIN processing_stages p ON p.id=a.stage_id
        WHERE p.job_id=:'job'::uuid AND a.kind LIKE 'gapgpt_%')
FROM processing_stages s WHERE s.job_id=:'job'::uuid;
""",
                real_job,
            )
            == "4|1|0"
        )
        with httpx.Client(base_url=endpoint, timeout=15, trust_env=False) as client:
            response = client.get("/api/v1/reviews", headers=auth, params={"job_id": real_job})
            assert response.status_code == 200
            [review] = response.json()["items"]
            assert review["complaint_id"] is None
    finally:
        for name in started:
            subprocess.run(["docker", "stop", name], check=True, timeout=30, capture_output=True)
        compose("stop", "publisher")
