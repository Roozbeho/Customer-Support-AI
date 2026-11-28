# Part 2 — Real AI pipeline and intelligent routing

**Status:** Requirements for a coding agent, not an implementation report. Part 1 has been reported complete by the user; inspect the actual repository to verify its contracts. Do not reimplement Part 1. This document and the accompanying Part 2 files govern the new phase; preserve approved Part 1 invariants and explicitly reconcile conflicting historical instructions (e.g. mock-only restrictions applied to Part 1, not this phase).

## Mandatory execution efficiency
Follow `09-execution-efficiency-policy.md` across planning, implementation, review and resumption. Reuse Part 1 code/tests, inspect the repository once then scope reads by impact, keep progress/evidence, avoid redundant model loads, run focused tests after changes and the complete applicable regression suite at final acceptance. No reduction in required quality, coverage, security, real inference or acceptance gates.

## Mission
Implement, execute, debug and verify real AI processing for the existing Persian customer-support system. Recorded calls arrive through the existing API, are securely persisted, and are processed asynchronously. One call may contain no complaint, one complaint, several independent problems, or problems involving multiple departments. The result must be a traceable complaint summary, original evidence and a decision about responsible departments, using existing ticket/review workflows. Do not assume one call equals one ticket. Do not build the frontend or real CRM/call-center integrations now.

## Fixed decisions

| Component | Required choice |
|---|---|
| Backend / persistence / tasks | Existing FastAPI, PostgreSQL, SQLAlchemy/Alembic, RabbitMQ, Celery, MinIO, Redis and auth from Part 1 |
| ASR | `areffarhadi/Taraneh-WLarge` (Whisper-large-v3 derivative), local GPU-first |
| Decision model | `Nimruz/Mizan-v3-3B`, local CUDA, INT4 via bitsandbytes NF4 + SystemOne release loader |
| Generative LLM | GapGPT API only, model `qwen3.6-35b-a3b` |
| LLM roles | Evidence extraction, grouping independent complaints, concise Persian summaries; no department classification |
| Audio | FFmpeg / existing audio utilities; mono 16 kHz where model requires it, timestamp preservation; lightweight optional VAD only if already supported or clearly beneficial |
| Diarization | Explicitly disabled/deferred. No pyannote, speaker identification or role inference; no downloads for it |
| Hardware | User's NVIDIA GPU with approximately 6 GiB VRAM; CPU fallback permitted for Taraneh only after GPU ladder fails |
| Model acquisition | All new torch/CUDA and model-weight downloads are manual regardless of size; all other >1 GB or unknown likely-large acquisitions require user handoff |
| Tests | Focused comprehensive coverage of changed behavior; minimal paid API calls, short real inference smoke tests; no sprawling benchmarks |

Use existing uv/lockfile, Docker/Compose, testing and coding conventions. Keep the backend environment CPU-oriented; isolate CUDA/ML dependencies in a local model runtime or separate ML environment compatible with existing provider interfaces. Do not add an unnecessary new stack. Prefer existing HTTP provider interfaces if available. Preserve mock providers for fast tests and development. Production real-AI mode must never silently fall back to mocks. Do not put GPU dependencies into the general API container unnecessarily.

## Required end-to-end pipeline

```mermaid
flowchart TD
    A[Existing call registration / MinIO] --> B[Audio validation and bounded preprocessing]
    B --> T[Local Taraneh ASR]
    T --> P[Persist original transcript and timestamps]
    P --> M[Local INT4 Mizan decision]
    P --> G[GapGPT Qwen evidence + summaries]
    M --> J[Existing durable result join]
    G --> J
    J --> E[Align complaints using original evidence]
    E --> V[Validate decisions / evidence / policies]
    V --> R[Existing routing and ticket or review]
```

Mizan and GapGPT independently consume the same original transcript (or source-derived segments with IDs). The classification branch must never consume a generated summary. LLM identifies and summarizes complaints in a single structured response wherever practical to reduce token costs; if the existing architecture separates extraction and summarization, persist/reuse the single validated response and adapt both providers without a second paid call. For a multi-complaint call, map each complaint to original evidence segments and, if needed, run Mizan on those original segments and bounded neighboring context. Store call-level and per-complaint decisions separately. Never indiscriminately assign all predicted departments to all complaints. On disagreement, missing evidence, invalid output, ambiguity or low confidence use existing review policy. Do not silently route from partial outputs.

## Work boundaries and execution

1. Inspect real repository, read `AGENTS.md`, relevant approved Part 1 docs and actual code/test state once during initial discovery; record baseline revision, existing provider contracts, current tests, job/branch/ticket state and environment. Do not overwrite existing `AGENTS.md`; merge the Part 2 agent addendum after approval.
2. Plan and independently review before implementation. Record real paths, compatible versions, dependency installation/download estimates, GPU strategy, milestones and test commands. Never assume baseline code matches the original proposal.
3. Implement only approved Part 2 changes. Reuse schema and orchestration; add minimal backward-compatible migrations only if necessary, with tests and rollback/compatibility notes. Do not weaken Part 1 security or durability.
4. Use synthetic data for all live tests. Do not transmit actual customer transcripts to GapGPT until the company explicitly authorizes external processing and the data-handling policy. Gate external processing in real operational mode and redact/minimize sensitive data; preserve local source evidence. Never send audio, credentials or unnecessary customer metadata to GapGPT.
5. Execute focused test gates per milestone, inspect actual outputs, fix failures and rerun relevant regressions. Use short deterministic real smoke tests. Do not claim actual GPU/API functionality if not exercised. No absolute bug-free guarantee.
6. Stop at manual download gates; resume from the recorded checkpoint after user confirmation. Continue only when approved and required files are present. Do not keep retrying a blocked large download or spend tokens monitoring it.
7. Document model provenance (repository revision, runtime, dtype/quantization, device, prompt version, provider/model, policy, stage/run ID), actual latency and peak VRAM, limitations and user actions. Preserve original transcript and evidence across retries and reprocessing.

## Companion documents
- `02-runtime-and-download-policy.md`: hard download gate, GPU environment, isolation and manual resume.
- `09-execution-efficiency-policy.md`: mandatory manual downloads, reuse, scoped inspection, progress, valid evidence and full final regression.
- `03-taraneh-asr.md`: preprocessing, inference ladder, contracts and short tests.
- `04-mizan-int4.md`: mandatory CUDA INT4 loading, typed SystemOne, classification and smoke tests.
- `05-gapgpt-llm.md`: verified API endpoint, secret handling, structured extraction and token/call caps.
- `06-pipeline-integration.md`: real provider wiring, alignment, validation, reliability and privacy.
- `07-implementation-and-test-plan.md`: milestones, focused test suite and acceptance criteria.
- `08-progress-and-handoff.md`: checkpoint, evidence and final report template.

## Definition of done
Existing Part 1 features remain compatible, targeted baseline/impact-based checks pass and the complete applicable Part 1 + Part 2 offline regression suite and global quality gates pass on the final candidate. Real Taraneh transcribes a short Persian audio sample (GPU ladder attempted and measured; CPU only if needed). Mizan actually loads in INT4 on the user's CUDA GPU and performs real SystemOne classification with evidence of 4-bit modules, device and VRAM. GapGPT calls the exact configured Qwen model with valid structured Persian output in a bounded synthetic smoke test. Original-text classification and extraction branches remain independent, persisted and joined safely. One real end-to-end synthetic call is processed through the actual existing backend/broker/workers if feasible, with artifacts, decisions and expected ticket/review state persisted. No real customer data sent without authorization. All changed paths have focused tests, no large unauthorized downloads, no exposed API keys, no diarization, no silent mock or model fallback. Report blocked checks honestly and do not mark full acceptance if mandatory real checks remain unverified.
