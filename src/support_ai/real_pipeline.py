"""Real providers over the existing durable workflow and original evidence."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from functools import partial
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import UUID

from sqlalchemy import Engine, Row, select

from support_ai.gapgpt import (
    LEGACY_PROMPT_VERSION,
    PROMPT_VERSION,
    Client,
    GatewayError,
    Projected,
    Source,
    combine_windows,
    projection,
    request_identity,
    windows,
)
from support_ai.gapgpt_state import (
    APPROVED_SYNTHETIC_SHA256,
    Ledger,
    LiveGate,
    assert_dispatch_authority,
    record_result,
    reserve,
)
from support_ai.local_ml.asr_contract import RealTranscript, to_transcript
from support_ai.local_ml.assets import MIZAN_REVISION
from support_ai.local_ml.audio_worker import transcribe
from support_ai.local_ml.mizan_contract import Choice, MizanOutput, Noul
from support_ai.local_ml.wire import (
    REQUEST_BYTES,
    Audio,
    Classify,
    Department,
    Request,
    SourceSegment,
    call,
)
from support_ai.logging import log_event
from support_ai.persistence.schema_v1 import audio_files, upload_attempts
from support_ai.persistence.storage import ObjectReference, ObjectStorage
from support_ai.providers import (
    AudioInput,
    Candidate,
    Decision,
    Extraction,
    Outcome,
    Provenance,
    ProviderError,
)
from support_ai.runs import CUSTOMER_REAL_BINDINGS, LEGACY_REAL_BINDINGS, REAL_BINDINGS
from support_ai.settings import Settings
from support_ai.workflow import Lease, StageError

REAL_STAGE_SECONDS = 145.0
MAX_ALIGNMENT = 4
NEGATIVE_CHOICE_MIN = 0.80
NEGATIVE_SIGNAL_MAX = 0.20
MIZAN_PROVENANCE = Provenance(
    provider="local_mizan",
    model="Nimruz/Mizan-v3-3B",
    model_version="native-nf4-v2",
    model_revision=MIZAN_REVISION,
    synthetic=False,
)


def department_snapshot(info: Row[Any]) -> tuple[Department, ...]:
    return tuple(
        Department(
            code=item["code"],
            description="\n".join(
                f"{label}: {item[field]}"
                for field, label in (
                    ("description", "شرح"),
                    ("responsibilities", "مسئولیت"),
                    ("routing_instructions", "راهنمای ارجاع"),
                )
                if item.get(field)
            ),
        )
        for item in info.snapshot["departments"]
    )


def map_decision(
    original: RealTranscript, policy: UUID, output: MizanOutput | None
) -> tuple[Decision, str | None]:
    base = Decision(
        transcript_id=original.id,
        policy_version=policy,
        kind="explicit",
        outcome=Outcome.INSUFFICIENT_INFORMATION,
        requires_review=True,
        provenance=MIZAN_PROVENANCE,
    )
    if output is None or output.incomplete or not output.head_executed:
        return base, None
    primaries: set[str] = set()
    primary_confidence = []
    complaint, unresolved, ambiguous = [], [], []
    scores: dict[str, float] = {}
    for item in output.passes:
        for key, score in item.result.answers.items():
            if key == "primary" and isinstance(score, Choice):
                primaries.add(score.choice)
                primary_confidence.append(score.confidence)
            if isinstance(score, Noul):
                if key.startswith("department_"):
                    code = key.removeprefix("department_")
                    scores[code] = max(scores.get(code, 0.0), score.noul)
                if key == "complaint":
                    complaint.append(score.noul)
                if key == "resolved":
                    unresolved.append(1.0 - score.noul)
                if key == "ambiguous":
                    ambiguous.append(score.noul)
    if (
        primaries == {"outcome:no_complaint"}
        and min(primary_confidence) >= NEGATIVE_CHOICE_MIN
        and complaint
        and max(complaint) <= NEGATIVE_SIGNAL_MAX
        and ambiguous
        and max(ambiguous) <= NEGATIVE_SIGNAL_MAX
        and unresolved
        and min(unresolved) >= 1 - NEGATIVE_SIGNAL_MAX
    ):
        return base.model_copy(
            update={"outcome": Outcome.NO_COMPLAINT, "requires_review": False}
        ), None
    if len(primaries) != 1 or not complaint or max(complaint) < 0.5:
        return base, None
    selected = next(iter(primaries))
    if selected not in scores:
        return base, None
    return Decision(
        transcript_id=original.id,
        policy_version=policy,
        outcome=Outcome.COMPLAINT,
        scores=tuple(sorted(scores.items())),
        provenance=MIZAN_PROVENANCE,
        requires_review=(
            not ambiguous or max(ambiguous) >= 0.5 or not unresolved or min(unresolved) < 0.5
        ),
    ), selected


def original_sources(
    original: RealTranscript, candidate: Candidate | None = None
) -> tuple[SourceSegment, ...]:
    if candidate is None:
        return tuple(
            SourceSegment(id=str(segment.id), text=segment.text) for segment in original.segments
        )
    bounds: dict[int, tuple[int, int]] = {}
    for index, segment in enumerate(original.segments):
        matches = [ref for ref in candidate.evidence if ref.segment_id == segment.id]
        if matches:
            start = max(0, min(ref.start for ref in matches) - 120)
            end = min(len(segment.text), max(ref.end for ref in matches) + 120)
            bounds[index] = (start, end)
    for index, (start, end) in tuple(bounds.items()):
        if start == 0 and index > 0:
            size = len(original.segments[index - 1].text)
            bounds.setdefault(index - 1, (max(0, size - 120), size))
        if end == len(original.segments[index].text) and index + 1 < len(original.segments):
            bounds.setdefault(index + 1, (0, min(120, len(original.segments[index + 1].text))))
    return tuple(
        SourceSegment(
            id=str(original.segments[index].id),
            text=original.segments[index].text[start:end],
            offset=start,
        )
        for index, (start, end) in sorted(bounds.items())
    )


class Runtime:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.loop: asyncio.Runner | None = None
        self.client: Client | None = None

    @property
    def socket(self) -> Path:
        if not self.settings.ml_socket:
            raise StageError("real_runtime_unavailable", retryable=True)
        return Path(self.settings.ml_socket)

    def close(self) -> None:
        if self.loop is not None:
            try:
                if self.client is not None:
                    self.loop.run(self.client.close())
            finally:
                self.loop.close()

    def classify(
        self,
        original: RealTranscript,
        departments: tuple[Department, ...],
        policy: UUID,
        deadline: float,
        cancelled: Callable[[], bool],
        candidate: Candidate | None = None,
    ) -> tuple[Decision, str | None, MizanOutput | None]:
        sources = original_sources(original, candidate)
        output = None
        if sources:
            request = Request(
                deadline=deadline, body=Classify(segments=sources, departments=departments)
            )
            if len(request.model_dump_json().encode()) > REQUEST_BYTES:
                decision, primary = map_decision(original, policy, None)
                return decision, primary, None
            response = call(
                self.socket,
                request,
                cancelled=cancelled,
            )
            output = MizanOutput.model_validate_json(json.dumps(response))
        decision, primary = map_decision(original, policy, output)
        return decision, primary, output

    def extract(
        self,
        engine: Engine,
        lease: Lease,
        info: Row[Any],
        original: RealTranscript,
        deadline: float,
        cancelled: Callable[[], bool],
        prompt_version: str = PROMPT_VERSION,
    ) -> Projected:
        config = self.settings
        outcome = partial(projection, original, prompt_version=prompt_version)
        if not original.segments:
            return outcome("complete", code="no_speech")
        customer = info.provider_bindings == CUSTOMER_REAL_BINDINGS
        gate = LiveGate(
            isolated=config.environment == "test" and config.test_project is not None,
            enabled=config.gapgpt_live_enabled,
            fixture_sha256=config.gapgpt_fixture_sha256,
        )
        if not (config.gapgpt_customer_export if customer else gate.allows(info.audio_sha256)):
            return outcome("withheld", code="gapgpt_export_not_approved")
        if cancelled() or monotonic() >= deadline:
            raise StageError("gapgpt_cancelled", retryable=True)
        try:
            batches = windows(original, prompt_version, full_transcript=customer)
        except GatewayError as exc:
            return outcome("incomplete", code=exc.code)
        if not customer and len(batches) != 1:
            return outcome("incomplete", code="gapgpt_synthetic_window_bound")
        if (
            not config.gapgpt_api_key_file
            or not config.gapgpt_proxy
            or (not customer and not config.gapgpt_ledger)
        ):
            raise StageError("gapgpt_configuration_or_model", retryable=False)
        if self.client is None:
            try:
                with Path(config.gapgpt_api_key_file).open(encoding="ascii") as source:
                    key = source.read(513).strip()
                if len(key) > 512:
                    raise ValueError("invalid key length")
                self.client = Client(key, proxy=config.gapgpt_proxy)
            except (ValueError, OSError, GatewayError):
                raise StageError("gapgpt_key_missing_or_invalid", retryable=False) from None
            self.loop = asyncio.Runner()
        ledger = (
            Ledger(Path(config.gapgpt_ledger)) if config.gapgpt_ledger and not customer else None
        )
        try:
            results = [
                self._extract_window(
                    engine,
                    lease,
                    original,
                    sources,
                    index,
                    ledger,
                    deadline,
                    cancelled,
                    prompt_version,
                )
                for index, sources in enumerate(batches)
            ]
            return combine_windows(original, results)
        except GatewayError as exc:
            if exc.code in {
                "gapgpt_authentication",
                "gapgpt_configuration_or_model",
                "gapgpt_wrong_model",
            }:
                raise StageError(exc.code, retryable=False) from None
            if exc.code == "gapgpt_fence_lost":
                raise StageError(exc.code, retryable=True) from None
            return outcome("incomplete", code=exc.code, diagnostics=exc.diagnostics)

    def _extract_window(
        self,
        engine: Engine,
        lease: Lease,
        original: RealTranscript,
        sources: list[Source],
        index: int,
        ledger: Ledger | None,
        deadline: float,
        cancelled: Callable[[], bool],
        prompt_version: str,
    ) -> Projected:
        if self.loop is None or self.client is None:
            raise RuntimeError("GapGPT client has no process event loop")
        if cancelled() or monotonic() >= deadline:
            raise GatewayError("gapgpt_cancelled")
        identity = request_identity(sources, original, prompt_version)
        attempt = reserve(engine, lease, index, identity, ledger, prompt_version)
        if isinstance(attempt, Projected):
            return attempt
        result = None
        try:
            assert_dispatch_authority(engine, lease)
            if cancelled() or monotonic() >= deadline:
                raise GatewayError("gapgpt_cancelled")
            result = self.loop.run(
                self.client.generate(original, sources, deadline, cancelled, prompt_version)
            )
            try:
                record_result(engine, lease, index, identity, attempt, result)
            except GatewayError as exc:
                raise StageError(exc.code, retryable=exc.code == "gapgpt_fence_lost") from exc
        except (GatewayError, StageError) as exc:
            if ledger is not None:
                try:
                    diagnostics = exc.diagnostics if isinstance(exc, GatewayError) else None
                    ledger.settle(
                        attempt, "failed", code=exc.code, result=result, diagnostics=diagnostics
                    )
                except GatewayError:
                    log_event("gapgpt_live_settlement_unavailable", attempt=attempt)
            raise
        if ledger is not None:
            try:
                ledger.settle(attempt, "succeeded", result=result)
            except GatewayError:
                log_event("gapgpt_live_settlement_unavailable", attempt=attempt)
        return result


def _with_metadata(
    body: dict[str, object], metadata: dict[str, object], started: float
) -> dict[str, object]:
    return {**body, "_runtime": metadata, "execution_ms": round((monotonic() - started) * 1000)}


def execute(
    engine: Engine,
    storage: ObjectStorage | None,
    lease: Lease,
    info: Row[Any],
    runtime: Runtime,
    cancelled: Callable[[], bool],
    started: float,
) -> dict[str, object]:
    from support_ai.pipeline import _model_body, _read_artifact

    if info.provider_bindings not in (REAL_BINDINGS, LEGACY_REAL_BINDINGS, CUSTOMER_REAL_BINDINGS):
        raise StageError("provider_version_unavailable", retryable=False)
    deadline = started + REAL_STAGE_SECONDS
    if lease.name == "transcribe":
        if storage is None:
            raise StageError("storage_unavailable", retryable=True)
        with engine.connect() as db:
            media = db.execute(
                select(audio_files, upload_attempts.c.bucket, upload_attempts.c.object_key)
                .join(upload_attempts, upload_attempts.c.id == audio_files.c.attempt_id)
                .where(audio_files.c.id == lease.audio)
            ).one()
        reference = ObjectReference(media.bucket, media.object_key)
        if media.sha256 != info.audio_sha256 or media.availability != "AVAILABLE":
            raise ProviderError("recording_unavailable", retryable=False)
        source = AudioInput(
            call_id=info.call_id,
            run_id=info.id,
            audio_id=lease.audio,
            reference=reference,
            duration_ms=media.duration_ms,
            scenario="real",
        )
        output = transcribe(
            storage,
            reference,
            runtime.socket,
            Request(
                deadline=deadline,
                body=Audio(
                    size=media.byte_count, sha256=info.audio_sha256, duration_ms=media.duration_ms
                ),
            ),
            cancelled,
        )
        if output.disposition == "incomplete":
            raise StageError(
                output.reason or "incomplete_asr",
                retryable=False,
                partial=output.model_dump(mode="json"),
            )
        metadata = output.model_dump(mode="json", exclude={"segments"})
        metadata["timestamp_sources"] = [segment.time_source for segment in output.segments]
        metadata["input_class"] = (
            "approved_synthetic"
            if info.audio_sha256 == APPROVED_SYNTHETIC_SHA256
            else "unclassified"
        )
        return _with_metadata(
            to_transcript(source, output).model_dump(mode="json"), metadata, started
        )

    with engine.connect() as db:
        original = RealTranscript.model_validate(
            _model_body(_read_artifact(db, info.id, "transcribe"))
        )
        if lease.name == "summarize":
            extraction_artifact = _read_artifact(db, info.id, "extract", include_runtime=True)
            window_count = extraction_artifact["_runtime"].get("window_count", 1)
            window_records = [
                _read_artifact(db, info.id, "extract", kind=f"gapgpt_result_{index}")
                for index in range(window_count)
            ]
            record = combine_windows(
                original,
                [
                    Projected.model_validate_json(json.dumps(stored["projection"]))
                    for stored in window_records
                ],
            )
            if not record.summary.valid_for(original, record.extraction):
                raise StageError("invalid_summary_evidence", retryable=False)
            return _with_metadata(
                record.summary.model_dump(mode="json"), {"shared_extraction": True}, started
            )
        if lease.name == "route":
            extracted = _read_artifact(db, info.id, "extract", include_runtime=True)
            classified = _read_artifact(db, info.id, "classify", include_runtime=True)
    if lease.name == "classify":
        decision, primary, native_output = runtime.classify(
            original, department_snapshot(info), info.policy_id, deadline, cancelled
        )
        return _with_metadata(
            decision.model_dump(mode="json"),
            {
                "primary": primary,
                "native": native_output.model_dump(mode="json") if native_output else None,
            },
            started,
        )
    if lease.name == "extract":
        prompt_version = (
            LEGACY_PROMPT_VERSION
            if info.provider_bindings == LEGACY_REAL_BINDINGS
            else PROMPT_VERSION
        )
        result = runtime.extract(engine, lease, info, original, deadline, cancelled, prompt_version)
        return _with_metadata(
            result.extraction.model_dump(mode="json"),
            result.model_dump(mode="json", exclude={"extraction", "summary"}),
            started,
        )
    if lease.name != "route":
        raise StageError("unknown_stage", retryable=False)

    extraction = Extraction.model_validate(_model_body(extracted))
    decision = Decision.model_validate(_model_body(classified))
    review_reason = None
    disposition = extracted["_runtime"]["disposition"]
    if original.disposition == "no_speech":
        review_reason = "no_speech"
    elif disposition != "complete":
        review_reason = f"extraction_{disposition}"
    elif (decision.outcome == Outcome.NO_COMPLAINT) != (not extraction.items):
        review_reason = "branch_disagreement"
    elif not extraction.items and decision.requires_review:
        review_reason = "decision_review"

    proposals: list[dict[str, object]] = []
    alignments: list[dict[str, object]] = []
    for index, candidate in enumerate(extraction.items):
        valid = all(ref.valid_for(original) for ref in candidate.evidence)
        primary = classified["_runtime"].get("primary")
        aligned = decision
        assessment = (
            extracted["_runtime"].get("candidates", {}).get(str(candidate.extraction_id), {})
        )
        if not valid:
            primary = None
        elif len(extraction.items) > 1 or decision.requires_review or not primary:
            if index < MAX_ALIGNMENT:
                aligned, primary, native = runtime.classify(
                    original,
                    department_snapshot(info),
                    info.policy_id,
                    deadline,
                    cancelled,
                    candidate,
                )
                if native is not None:
                    alignments.append(
                        {
                            "candidate": str(candidate.extraction_id),
                            "native": native.model_dump(mode="json"),
                            "mapped": aligned.model_dump(mode="json"),
                        }
                    )
            else:
                primary = None
        proposals.append(
            {
                "candidate": candidate.model_dump(mode="json"),
                "primary": primary,
                "supporting": [],
                "score": dict(aligned.scores).get(primary) if primary is not None else None,
                "valid_evidence": valid,
                "review_reason": (
                    "resolved"
                    if candidate.resolved
                    else "candidate_uncertain"
                    if assessment.get("uncertain")
                    else "alignment_review"
                    if not primary
                    else "alignment_uncertain"
                    if aligned.requires_review
                    else None
                ),
                "resolution": assessment.get("resolution"),
                "priority": aligned.priority or 2,
            }
        )
    return _with_metadata(
        {
            "transcript_id": str(original.id),
            "review_reason": review_reason,
            "outcome": decision.outcome.value,
            "proposals": proposals,
            "policy_version": str(info.policy_id),
        },
        {
            "per_complaint": alignments,
            "extraction_outcome_code": extracted["_runtime"].get("outcome_code"),
        },
        started,
    )
