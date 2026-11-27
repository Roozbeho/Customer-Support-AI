# Part 2 integration guide — required interface design

**Status:** Forward-compatibility specification, not an implemented integration. Part 1 must establish these contracts using mocks and document actual import paths and extension points before handoff.

## 1. Future AI models

- ASR: Taraneh-WLarge (https://huggingface.co/areffarhadi/Taraneh-WLarge). Real implementation to be validated against model documentation in Part 2.
- Decision: Mizan-v3-3B (https://huggingface.co/Nimruz/Mizan-v3-3B). Non-generative decision provider; validate native output semantics and supported runtime in Part 2.
- Generative LLM: configurable, selected after Persian evidence/summary benchmark. No model selection or inference in Part 1.
- Future preprocessing: FFmpeg, VAD, dual-channel or diarization, speaker roles, timestamp preservation, Persian normalization.

## 2. Non-negotiable architecture

```mermaid
flowchart TD
    A[Audio] --> T[ASR and original transcript]
    T --> D[Mizan decision branch]
    T --> E[LLM extraction branch]
    E --> S[LLM summarization]
    T --> S
    D --> J[Durable result join]
    S --> J
    E --> J
    J --> L[Complaint alignment]
    T --> L
    L --> V[Validation and routing]
    V --> R[Human review or tickets]
```

Mizan receives original full transcript or original segments, department definitions and policy — NEVER generated summary as primary input. LLM independently receives original transcript and identifies evidence segment IDs, complaints and summaries. The summary may use extraction context. For future multi-complaint alignment, the backend can resolve IDs to original evidence and reclassify those original segments with Mizan, optionally adding surrounding original context. Preserve original call-level scores. Never blindly assign each extracted complaint to every predicted department. If classification and extraction disagree, evidence invalid/missing, or assignment uncertain, send for review. Part 1 alignment is deterministic mock logic only.

## 3. Typed provider contracts

Implement Pydantic schemas, versioned contract boundaries and typed protocols/adapters. Exact code names may be refined in the approved plan. Allow independent mock provider injection and future HTTP model-serving adapters. Store references rather than large broker payloads. Contracts are application-level schemas, not claims about native HF API formats.

### ASR: SpeechRecognitionProvider

Input: call/job/audio IDs, authorized object reference, processing config; output:

```json
{
  "call_id": "uuid", "provider": "mock_asr", "model_name": "mock-taraneh", "model_version": "1.0.0", "language": "fa", "synthetic": true,
  "full_text": "سفارش من هنوز به دستم نرسیده است.",
  "segments": [{"segment_id": "uuid", "speaker": "customer", "start_seconds": 5.0, "end_seconds": 12.0, "text": "سفارش من هنوز به دستم نرسیده است.", "confidence": 0.95}]
}
```

Preserve immutable original text, separately normalized text, stable segment IDs scoped to transcript version, start/end timestamps in original audio coordinates, speaker and role (unknown allowed), optional confidence and model provenance. Validate timestamp order/ranges and references. Do not manufacture confidence where unavailable.

### DecisionModelProvider

Input: original transcript/segments and version ID, active department definition/policy snapshot, permitted metadata, decision type. Output example:

```json
{
  "provider": "mock_mizan", "model_name": "mock-mizan", "model_version": "1.0.0", "synthetic": true, "decision_type": "multi_label",
  "department_scores": {"logistics": 0.96, "finance": 0.93, "technical_support": 0.04},
  "contains_complaint": true, "requires_review": false, "priority_score": 2, "metadata": {}
}
```

Define distinction between mutually exclusive categorical scores, independent multi-label scores, explicit no-complaint/unknown outcomes and optional priority/review semantics. Validate numeric ranges, finite values, expected department codes and decision-specific semantics. Do not assume calibrated scores. Persist call-level prediction even before complaints exist; support later complaint-level predictions.

### InformationExtractionProvider

Input: original versioned transcript with segment IDs and context; output:

```json
{
  "provider": "mock_extractor", "model_version": "1.0.0", "synthetic": true,
  "complaints": [{"extraction_id": "uuid", "title": "تأخیر در تحویل سفارش", "evidence_segment_ids": ["segment-uuid-1"], "requested_action": "پیگیری وضعیت سفارش", "status": "unresolved", "entities": {}}]
}
```

Allow zero or many complaints. Merge repeated statements of the same issue. Keep evidence tied to actual original segments from the correct version; invalid or cross-call evidence must fail validation or go to review. Extraction does not own department classification. Preserve requested actions, resolution status and optional entities.

### SummarizationProvider

Input: original transcript and extracted complaint references; output:

```json
{
  "provider": "mock_summarizer", "model_version": "1.0.0", "synthetic": true,
  "summaries": [{"extraction_id": "uuid", "summary": "مشتری اعلام کرده است که سفارش او در زمان مقرر تحویل داده نشده است.", "evidence_segment_ids": ["segment-uuid-1"]}]
}
```

One summary per applicable complaint, consistent IDs, evidence references validated. Keep generated text distinguishable from original evidence. No generated summary in classifier request. No real hallucination/semantic-quality guarantees from mocks.

## 4. Provenance and durable orchestration

Persist provider, model name/version/revision, prompt version, pipeline version, routing policy version, input/output artifact references, inference duration and timestamp, synthetic flag and config/quantization metadata where applicable. Null unavailable fields explicitly. Version results on reprocessing. Persist each branch completion; join checks required successful artifacts and is duplicate-safe, regardless of completion order. Retries resume only failed stages. If one branch fails permanently, record failure/review policy, never silently auto-route incomplete results. Fencing prevents stale workers from overwriting. Keep references stable across retries.

## 5. Deterministic mock scenarios

| Fixture | Expected result |
|---|---|
| no_complaint | no complaint/ticket; successful processing |
| single_logistics | logistics complaint and ticket |
| single_finance | finance complaint and ticket |
| multiple_complaints | separate evidence groups and tickets |
| multiple_departments | one primary and appropriate supporting assignments |
| low_confidence | review, no automatic assignment |
| unknown / insufficient_information | review |
| resolved | behavior follows documented mock policy |
| invalid_evidence | validation failure or review; no unsafe routing |
| disagreement | review or deterministic alignment according to fixture |
| transient_failure | bounded retry and recovery |
| permanent_failure | terminal failure |
| slow_provider | timeout or controlled processing |
| duplicate_result | no duplicate side effects |

Synthetic audio fixtures and explicit development/test scenario selection only; do not present synthetic transcript as recognized speech or expose scenario override in production. Tests must exercise actual async worker path and contract invalidity, optional metadata, score semantics, unknown codes, version IDs and independence of branches.

## 6. Handoff requirements (implementation agent fills)

Document actual files/classes and replacement steps for MockSpeechRecognitionProvider → TaranehSpeechRecognitionProvider; MockDecisionModelProvider → MizanDecisionModelProvider; MockInformationExtractionProvider and MockSummarizationProvider → LLM providers. Record exact input/output schemas, provider registry/config, timeout/retry policies, model server HTTP interface extension points, model metadata, artifact storage, queue ownership, GPU worker scaling, timestamp/role requirements, branch join and alignment extension. Explain how to run provider contract tests without GPUs. Do not implement/download real AI now. Do not promise zero schema evolution; keep migration-compatible versioned contracts and explain actual gaps.

Actual interface paths: **Not implemented yet**.
Verified replacement tests: **Not run**.
Part 2 readiness: **Pending Part 1 implementation**.
