"""Independent model execution and the PostgreSQL fan-out and join."""

from collections.abc import Callable, Mapping
from datetime import datetime
from time import monotonic, sleep
from typing import Any
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import Connection, Engine, Row, exists, insert, select, update

from support_ai.local_ml.asr_contract import RealTranscript
from support_ai.persistence.schema_v1 import (
    audio_files,
    calls,
    model_predictions,
    processing_artifacts,
    processing_jobs,
    processing_stages,
    routing_policies,
    transcript_segments,
    transcripts,
    upload_attempts,
)
from support_ai.persistence.storage import ObjectReference, ObjectStorage
from support_ai.providers import (
    AudioInput,
    Decision,
    Extraction,
    Outcome,
    Policy,
    ProviderError,
    Providers,
    Summary,
    Transcript,
    TranscriptInput,
    fixture_department,
    normalize_persian,
)
from support_ai.real_pipeline import Runtime, execute
from support_ai.runs import CUSTOMER_REAL_BINDINGS, REAL, REAL_BINDINGS
from support_ai.ticket_effects import apply_route
from support_ai.workflow import ACTIVE, Lease, StageError, _time, schedule, validate_recording

_TESTING_LAGS = {
    ("m10_classify_lag", "classify"): 5,
    ("m10_classify_lag", "extract"): 2,
    ("m10_extract_lag", "extract"): 5,
    ("m10_extract_lag", "classify"): 2,
    ("m13_finish_race", "classify"): 5,
    ("m13_finish_race", "extract"): 5,
    ("m10_summary_lag", "summarize"): 4,
    ("m08_retry", "transcribe"): 8,
}


def _read_artifact(
    db: Connection,
    job: UUID,
    stage: str,
    *,
    kind: str | None = None,
    include_runtime: bool = False,
) -> dict[str, Any]:
    stored = db.execute(
        select(processing_artifacts.c.body, processing_artifacts.c.provenance)
        .join(processing_stages, processing_stages.c.id == processing_artifacts.c.stage_id)
        .where(
            processing_stages.c.job_id == job,
            processing_stages.c.name == stage,
            processing_artifacts.c.kind == (kind or stage),
        )
    ).one()
    body: dict[str, Any] = stored.body
    if include_runtime:
        return {**body, "_runtime": stored.provenance.get("runtime", {})}
    return body


def _policy(row: Row[Any]) -> Policy:
    return Policy(
        version=row.policy_id,
        threshold=row.snapshot["threshold"],
        codes=tuple(department["code"] for department in row.snapshot["departments"]),
    )


def _routing(
    original: Transcript,
    extraction: Extraction,
    decision: Decision,
    policy: Policy,
    root: Row[Any],
    scenario: str,
) -> dict[str, object]:
    predictions = dict(decision.scores)
    segments = {segment.id: segment for segment in original.segments}
    proposals = []
    for candidate in extraction.items:
        valid = all(ref.valid_for(original) for ref in candidate.evidence)
        codes = {
            fixture_department(segments[ref.segment_id])
            for ref in candidate.evidence
            if ref.segment_id in segments
        }
        primary = next(iter(codes)) if len(codes) == 1 else None
        score = predictions.get(primary) if primary is not None else None
        reason = None
        if root.run_number > 1:
            reason = "reprocess"
        elif not valid:
            reason = "invalid_evidence"
        elif decision.outcome != Outcome.COMPLAINT or decision.requires_review:
            reason = "decision_review"
        elif candidate.resolved:
            reason = "resolved"
        elif primary is None or not decision.matches_policy(policy):
            reason = "unmapped"
        elif score is None:
            reason = "missing_department_score"
        elif score < policy.threshold:
            reason = "low_confidence"
        supporting = (
            ["sales"]
            if scenario == "multiple_departments"
            and primary == "logistics"
            and "sales" in predictions
            and predictions["sales"] >= policy.threshold
            else []
        )
        proposals.append(
            {
                "candidate": candidate.model_dump(mode="json"),
                "primary": primary,
                "supporting": supporting,
                "score": score,
                "valid_evidence": valid,
                "review_reason": reason,
                "priority": decision.priority or 2,
            }
        )
    review_reason = None
    if not proposals and decision.outcome != Outcome.NO_COMPLAINT:
        review_reason = decision.outcome.value
    return {
        "transcript_id": str(original.id),
        "outcome": decision.outcome.value,
        "review_reason": review_reason,
        "proposals": proposals,
        "policy_version": str(policy.version),
    }


def run_stage(
    engine: Engine,
    storage: ObjectStorage | None,
    lease: Lease,
    *,
    test_faults: bool,
    registry: Providers | None = None,
    runtime: Runtime | None = None,
    cancelled: Callable[[], bool] = lambda: False,
) -> dict[str, object]:
    if lease.name == "validate_audio":
        if storage is None:
            raise StageError("storage_unavailable", retryable=True)
        return validate_recording(engine, storage, lease)
    providers = registry or Providers.mock_v1()
    started = monotonic()
    result: Transcript | Decision | Extraction | Summary
    try:
        with engine.connect() as db:
            info = db.execute(
                select(processing_jobs, calls.c.scenario, routing_policies.c.snapshot)
                .join(calls, calls.c.id == processing_jobs.c.call_id)
                .join(routing_policies, routing_policies.c.id == processing_jobs.c.policy_id)
                .where(processing_jobs.c.id == lease.event.job_id)
            ).one()
        if info.pipeline_version == REAL:
            if runtime is None:
                raise StageError("real_runtime_unavailable", retryable=True)
            return execute(engine, storage, lease, info, runtime, cancelled, started)
        with engine.connect() as db:
            component = {
                "transcribe": "asr",
                "classify": "decision",
                "extract": "extraction",
                "summarize": "summary",
            }.get(lease.name)
            if component is not None and info.provider_bindings.get(component) != "mock-v1":
                raise ProviderError("provider_version_unavailable", retryable=False)
            if lease.name == "transcribe":
                audio = db.execute(
                    select(
                        audio_files.c.duration_ms,
                        upload_attempts.c.bucket,
                        upload_attempts.c.object_key,
                    )
                    .join(upload_attempts, upload_attempts.c.id == audio_files.c.attempt_id)
                    .where(audio_files.c.id == lease.audio)
                ).one()
            else:
                original = Transcript.model_validate(
                    _model_body(_read_artifact(db, info.id, "transcribe"))
                )
                if lease.name in ("summarize", "route"):
                    extraction = Extraction.model_validate(
                        _model_body(_read_artifact(db, info.id, "extract"))
                    )
                if lease.name == "route":
                    decision = Decision.model_validate(
                        _model_body(_read_artifact(db, info.id, "classify"))
                    )
        scenario = info.scenario or "single_logistics"
        if test_faults:
            delay = _TESTING_LAGS.get((scenario, lease.name))
            if delay and lease.attempt == 1:
                sleep(delay)
            if scenario == "m10_summary_retry" and lease.name == "summarize" and lease.attempt == 1:
                raise ProviderError("provider_unavailable", retryable=True)
        if lease.name == "transcribe":
            result = providers.asr.transcribe(
                AudioInput(
                    call_id=info.call_id,
                    run_id=info.id,
                    audio_id=lease.audio,
                    reference=ObjectReference(audio.bucket, audio.object_key),
                    duration_ms=audio.duration_ms,
                    scenario=scenario,
                )
            )
            if test_faults and scenario == "review_invalid_transcript":
                result = result.model_copy(update={"full_text": "متن ناسازگار"})
            result = Transcript.model_validate(result.model_dump())
            if (result.call_id, result.run_id, result.audio_id, result.duration_ms) != (
                info.call_id,
                info.id,
                lease.audio,
                audio.duration_ms,
            ):
                raise ProviderError("invalid_transcript_identity", retryable=False)
        else:
            request = TranscriptInput(original=original, scenario=scenario, attempt=lease.attempt)
            if lease.name == "classify":
                result = providers.decision.classify(request, _policy(info))
                if test_faults and scenario in ("review_empty_scores", "review_missing_score"):
                    scores = () if scenario == "review_empty_scores" else (("finance", 0.9),)
                    result = result.model_copy(update={"scores": scores})
                result = Decision.model_validate(result.model_dump())
                if result.policy_version != info.policy_id:
                    raise ProviderError("invalid_policy_reference", retryable=False)
            elif lease.name == "extract":
                result = providers.extraction.extract(request)
            elif lease.name == "summarize":
                result = providers.summary.summarize(request, extraction)
                if not result.valid_for(original, extraction):
                    raise ProviderError("invalid_summary_evidence", retryable=False)
            elif lease.name == "route":
                return _routing(original, extraction, decision, _policy(info), info, scenario)
            else:
                raise ProviderError("unknown_stage", retryable=False)
            if not isinstance(result, Transcript) and result.transcript_id != original.id:
                raise ProviderError("invalid_transcript_reference", retryable=False)
        body: dict[str, object] = result.model_dump(mode="json")
        body["execution_ms"] = round((monotonic() - started) * 1000)
        return body
    except ValidationError:
        raise StageError("provider_invalid_output", retryable=False) from None
    except ProviderError as error:
        raise StageError(error.code, retryable=error.retryable) from None


def _model_body(body: Mapping[str, object]) -> dict[str, object]:
    return {key: value for key, value in body.items() if key not in {"execution_ms", "_runtime"}}


def _transcript(body: Mapping[str, Any]) -> Transcript:
    model = (
        RealTranscript if body.get("provenance", {}).get("contract_version") == "2" else Transcript
    )
    return model.model_validate(_model_body(body))


def _advance(db: Connection, job: UUID, now: datetime, causation: UUID | None) -> int:
    root = db.execute(select(processing_jobs).where(processing_jobs.c.id == job)).one()
    stages = {
        row.name: row
        for row in db.execute(
            select(processing_stages).where(
                processing_stages.c.job_id == job,
            )
        ).all()
    }
    pending: list[str] = []
    if stages["validate_audio"].state == "SUCCEEDED" and stages["transcribe"].state == "PENDING":
        pending.append("transcribe")
    if stages["transcribe"].state == "SUCCEEDED":
        pending.extend(name for name in ("classify", "extract") if stages[name].state == "PENDING")
    summary = stages["summarize"]
    skipped = False
    if stages["extract"].state == "SUCCEEDED" and summary.state == "PENDING":
        extracted = _read_artifact(db, job, "extract", include_runtime=True)
        runtime = extracted["_runtime"]
        skip = None
        if root.pipeline_version == REAL:
            if runtime.get("outcome_code") == "no_speech":
                skip = "no_speech"
            elif runtime.get("disposition") == "withheld":
                skip = "gapgpt_export_not_approved"
            elif runtime.get("disposition") == "incomplete":
                skip = "summary_incomplete"
        if (
            skip is None
            and root.provider_bindings not in (REAL_BINDINGS, CUSTOMER_REAL_BINDINGS)
            and not extracted["items"]
        ):
            skip = "no_complaints"
        if skip is None:
            pending.append("summarize")
        else:
            skipped = True
            db.execute(
                update(processing_stages)
                .where(processing_stages.c.id == summary.id)
                .values(state="SKIPPED", error_code=skip)
            )
    summary_ready = (
        summary.state == "SUCCEEDED"
        or skipped
        or (
            summary.state == "SKIPPED"
            and summary.error_code
            in ("no_complaints", "no_speech", "gapgpt_export_not_approved", "summary_incomplete")
        )
    )
    if (
        stages["classify"].state == "SUCCEEDED"
        and stages["extract"].state == "SUCCEEDED"
        and summary_ready
        and stages["route"].state == "PENDING"
    ):
        pending.append("route")
    for name in pending:
        stage = stages[name]
        schedule(
            db,
            job_id=job,
            call_id=root.call_id,
            stage_id=stage.id,
            name=name,
            generation=stage.generation + 1,
            correlation_id=root.correlation_id,
            now=now,
            causation=causation,
        )
    return len(pending)


def persist(
    db: Connection,
    lease: Lease,
    result: dict[str, object],
    artifact: UUID,
    now: datetime,
) -> None:
    job_id = lease.event.job_id
    if lease.name == "transcribe":
        original = _transcript(result)
        db.execute(
            insert(transcripts).values(
                id=original.id,
                job_id=job_id,
                artifact_id=artifact,
                original_text=original.full_text,
                normalized_text=normalize_persian(original.full_text),
                language=original.language,
                duration_ms=original.duration_ms,
                synthetic=original.provenance.synthetic,
            )
        )
        if original.segments:
            db.execute(
                insert(transcript_segments),
                [
                    {
                        "id": segment.id,
                        "transcript_id": original.id,
                        "ordinal": ordinal,
                        "start_ms": segment.start_ms,
                        "end_ms": segment.end_ms,
                        "speaker_role": segment.role,
                        "original_text": segment.text,
                        "confidence": segment.confidence,
                    }
                    for ordinal, segment in enumerate(original.segments)
                ],
            )
    elif lease.name == "classify":
        decision = Decision.model_validate(_model_body(result))
        db.execute(
            insert(model_predictions).values(
                job_id=job_id,
                transcript_id=decision.transcript_id,
                artifact_id=artifact,
                decision_type=decision.kind,
                result={key: value for key, value in result.items() if key != "_runtime"},
            )
        )
    elif lease.name == "route":
        for name, body in (
            (
                "aggregation",
                {"outcome": result["outcome"], "policy_version": result["policy_version"]},
            ),
            (
                "alignment",
                {
                    "proposals": result["proposals"],
                    **({"runtime": result["_runtime"]} if "_runtime" in result else {}),
                },
            ),
            (
                "validation",
                {
                    "review_reason": result["review_reason"],
                    "transcript_id": result["transcript_id"],
                },
            ),
        ):
            db.execute(
                insert(processing_artifacts).values(
                    stage_id=lease.event.stage_id,
                    kind=name,
                    body=body,
                    contract_version="2" if "_runtime" in result else "1",
                    synthetic="_runtime" not in result,
                    provenance={"source_artifact": str(artifact)},
                )
            )
        summaries = {}
        if result["proposals"]:
            original = _transcript(_read_artifact(db, job_id, "transcribe"))
            extraction = Extraction.model_validate(
                _model_body(_read_artifact(db, job_id, "extract"))
            )
            eligible_ids = {
                str(item.extraction_id) for item in extraction.grounded_candidates(original)
            }
            stored = _read_artifact(db, job_id, "summarize")
            body = _model_body(stored)
            # Historical summaries could include text for unsafe candidates.
            body["items"] = [
                item
                for item in stored["items"]
                if item["extraction_id"] in eligible_ids and item["evidence"]
            ]
            summary = Summary.model_validate(body)
            if summary.valid_for(original, extraction):
                summaries = {item.extraction_id: item.text for item in summary.items}
        apply_route(
            db,
            job=job_id,
            call=lease.event.call_id,
            artifact=artifact,
            correlation=lease.event.correlation_id,
            result=result,
            summaries=summaries,
            now=now,
        )
    else:
        _advance(db, job_id, now, lease.event.event_id)
        return
    if lease.name in ("transcribe", "classify"):
        _advance(db, job_id, now, lease.event.event_id)


def resume_validated(engine: Engine) -> int:
    """Bring older validation-only runs into the provider workflow."""
    with engine.begin() as db:
        validation = processing_stages.alias("validated")
        pending = processing_stages.alias("pending_asr")
        jobs = (
            db.execute(
                select(processing_jobs.c.id)
                .where(
                    processing_jobs.c.state.in_(ACTIVE),
                    exists(
                        select(validation.c.id).where(
                            validation.c.job_id == processing_jobs.c.id,
                            validation.c.name == "validate_audio",
                            validation.c.state == "SUCCEEDED",
                        )
                    ),
                    exists(
                        select(pending.c.id).where(
                            pending.c.job_id == processing_jobs.c.id,
                            pending.c.name == "transcribe",
                            pending.c.state == "PENDING",
                        )
                    ),
                )
                .limit(20)
                .with_for_update(skip_locked=True)
            )
            .scalars()
            .all()
        )
        return sum(_advance(db, job, _time(db), None) for job in jobs)
