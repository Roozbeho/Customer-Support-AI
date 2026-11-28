# Part 2 integration guide — required interface design

**Status** Forward-compatibility specification aligned with the revised Part 1 proposal. Part 1 establishes these contracts using mocks and records actual import paths and verification at handoff. The revised Part 1 plan was approved November 27, 2026.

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

Mizan receives the original full transcript or original segments and the pinned department definitions and policy. The independently scheduled extractor receives the same immutable original transcript. The summarizer may use extraction context and original evidence. Keep summary prose out of Mizan requests and routing facts, including complaint existence, evidence, priority and department. The join can require a structurally valid summary artifact while routing relies on independent decisions and original evidence.

For future multi-complaint alignment, the backend can resolve evidence IDs to original segments and reclassify those originals with Mizan, optionally adding surrounding original context. Preserve call-level scores. Never broadcast all predicted departments to every complaint. Send disagreements, uncertain assignments or unsafe evidence to review. Part 1 aligns complaints with deterministic fixtures only.

## 3. Typed provider contracts

Implement Pydantic schemas, versioned contract boundaries and typed protocols/adapters. Exact code names may be refined in the approved plan. Allow independent mock provider injection and future HTTP model-serving adapters. Store references rather than large broker payloads. Contracts are application-level schemas, not claims about native HF API formats.

### ASR: SpeechRecognitionProvider

Input includes call/job/audio IDs, an authorized opaque audio reference and pinned processing configuration. Use the provider-independent Part 1 `ObjectStorage` contract to resolve the original. Keep SeaweedFS details, boto3 and credentials inside the infrastructure adapter. A model adapter receives an authorized, bounded input through the application boundary. A future remote serving transport needs separate, scoped authorization. Output example:

```json
{
  "call_id": "uuid", "provider": "mock_asr", "model_name": "mock-taraneh", "model_version": "1.0.0", "language": "fa", "synthetic": true,
  "full_text": "سفارش من هنوز به دستم نرسیده است.",
  "segments": [{"segment_id": "uuid", "speaker": "customer", "start_seconds": 5.0, "end_seconds": 12.0, "text": "سفارش من هنوز به دستم نرسیده است.", "confidence": 0.95}]
}
```

Preserve immutable original text, separately normalized text, stable segment IDs scoped to transcript version, start/end timestamps in original audio coordinates, speaker and role (unknown allowed), optional confidence and model provenance. Validate timestamp order, range and references. Use zero-based, end-exclusive Unicode code-point offsets into original segment text for optional evidence spans. A future preprocessing adapter must map trimmed or resampled coordinates back to the original audio. Leave unavailable confidence null.

### DecisionModelProvider

Input includes original transcript/segments and version ID, the run's pinned department definition and policy snapshot, permitted metadata and decision type. Output example:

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

Require one summary per applicable complaint, with consistent IDs and validated evidence references. Keep generated text distinguishable from original evidence. Document that mock tests prove contracts and provenance. Real semantic-quality measures belong to Part 2.

## 4. Provenance and durable orchestration

Persist provider, model name/version/revision, prompt and contract version, pipeline and routing-policy version, input/output references, timing, synthetic flag and config/quantization metadata where applicable. Null unavailable fields explicitly. Pin provider and policy revisions for a run. Publish classification and extraction readiness together after the committed transcript. Record each branch completion, schedule only one routing stage after validated required artifacts are ready, and explicitly skip summarization for empty extraction. Resume eligible failed and dependency-blocked work under a new execution generation and preserve successful outputs. A terminal required branch failure prevents automatic routing. The routing stage retains separate aggregation, alignment, validation and decision artifacts. A reprocess creates new candidate IDs, links results via review to stable same-call issues, and preserves prior evidence and tickets.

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
| resolved | review under the development policy |
| invalid_evidence | validation failure or review; no unsafe routing |
| disagreement | review or deterministic alignment according to fixture |
| transient_failure | bounded retry and recovery |
| permanent_failure | terminal failure |
| slow_provider | timeout or controlled processing |
| duplicate_result | no duplicate side effects |

Synthetic audio fixtures and explicit development/test scenario selection only; do not present synthetic transcript as recognized speech or expose scenario override in production. Tests must exercise actual async worker path and contract invalidity, optional metadata, score semantics, unknown codes, version IDs and independence of branches.

## 6. Handoff requirements (implementation agent fills)

Document actual files/classes and replacement steps from mock ASR and decision providers to Taraneh and Mizan, and from mock extraction and summarization to LLM providers. Record exact schemas, registry/config, bounded timeouts and retry ownership, HTTP model-serving seams, metadata and artifact storage, queue ownership and future GPU scaling, source timestamp and role semantics, join and alignment. Prove independent CPU-only provider substitution and unchanged classification/routing when only summary wording changes. Leave real models and weights for Part 2. Describe version-compatible evolution and existing contract gaps.

For Part 3, preserve stable API and issue IDs, source namespaces for telephony, versioned reference-only events, Persian Unicode and permission-checked byte-range playback. A future distributed object store may change deployment topology behind the adapter. Qualify coordinated PostgreSQL and storage backup/restore, replication and recovery separately. External effects require Part 3 integration and authorization. Part 1 records synthetic notification intents.

Actual interface paths: `src/support_ai/providers.py`.
Verified replacement tests: `make test-contract` passed 23 CPU-only contract cases..
Part 2 readiness: **Pending Part 1 implementation**.

### Provider output invariants

Build `Transcript.full_text` by joining the ordered original segment texts with a single U+0020 space. Preserve the segment text byte-for-byte and express local evidence spans as zero-based, end-exclusive Unicode code-point offsets. A contradictory ASR payload fails before the original is stored or text branches are queued.

A complaint decision needs scored department outputs or an explicit review-required disposition. An automatic assignment requires an explicit score for its department, even if the policy threshold is zero. A missing department score routes the candidate to review.

Emit one summary item with nonempty original evidence for each candidate whose extraction evidence is valid. Omit items for candidates with unsafe extraction references. The worker keeps those candidates and their original extraction artifacts for review. Valid siblings can proceed. References establish traceability, while semantic faithfulness remains a separate evaluation.
