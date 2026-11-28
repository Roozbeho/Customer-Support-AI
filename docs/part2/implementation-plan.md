# Part 2 implementation plan

**APPROVED — READY FOR IMPLEMENTATION**

Baseline: Part 1 commit `5a3a0513601605b8fe8dd7a47c4751525d8cd33f`. Add real Persian transcription, decision classification, and evidence extraction to the existing API, PostgreSQL workflow, RabbitMQ/Celery workers, and ticket and review lifecycle. Preserve mock mode. The deployed S3 implementation is SeaweedFS 4.55, qualified under [ADR 004](../architecture-decisions.md#adr-004--private-s3-storage-on-seaweedfs). This resolves references to MinIO in the initial Part 2 specifications. Frontend, real CRM and telephony integration, and external notifications remain outside Part 2.

Use the [repository map](repository-map.md), [decisions](architecture-decisions.md), [input register](user-inputs-required.md), and [progress ledger](08-progress-and-handoff.md) with the [specification](01-specification.md), [acceptance matrix](07-implementation-and-test-plan.md), and mandatory [efficiency policy](09-execution-efficiency-policy.md). The user approved this [independently reviewed plan](architecture-review.md) on November 28, 2026. Implementation remains paused until the user directs it to start. This plan supplies the approved execution details for the original specifications. The mandatory efficiency policy and acceptance criteria continue to apply. Preserve Part 1 history when merging the Part 2 agent addendum after approval.

## Stages 0–1 · Baseline, runtime, and manual checkpoint

Independent review passed 55 provider, settings and OIDC tests with zero skips. The planner’s focused baseline passed 64 tests in 2.32 seconds with zero skips. The prior Part 1 local acceptance recorded 143 passing tests, zero skips, 92.08% application line coverage and passing critical coverage thresholds. Hosted CI remains unverified. Planning did not start the live stack.

```bash
HF_HUB_OFFLINE=1 UV_OFFLINE=1 uv run --locked --no-sync pytest -q \
  --require-no-skips tests/unit tests/contract/test_providers.py \
  tests/api/test_bootstrap.py tests/security/test_oidc.py
```

Reuse the observed host `.venv/bin/python` directly. Pin and document the isolated ML dependency inventory and wheel sources for clean installs. Recheck driver and version drift. Keep CUDA packages out of CPU images, backend lock and ordinary CI. Use host CUDA directly. Protect the observed environment with `UV_OFFLINE=1 UV_NO_SYNC=1` for host gates.

Use one project-scoped Unix socket, with a mapped supplementary group for the non-root audio, text and routing workers and read-only directory mounts. The host spool is private. Use bounded typed requests, stream only verified audio bytes and reject caller-supplied host paths. The runner has no S3, DB or GapGPT credentials and no outbound access. Readiness verifies configuration and assets without loading models or making external calls. Test worker permissions, unrelated service denial and restart. **P2R-02, P2R-06.**

Use a stable lock per physical GPU UUID. The supervisor and child hold the same locked file description. Spawn a fresh interpreter and confirm parent-death handling before CUDA initialization. Track prior process identity across restart and verify its CUDA allocations have cleared before reusing the device. Fail closed if ownership is uncertain. Use batch size one, one resident GPU model, bounded fair admission, and warm reuse for consecutive same-model requests. On disconnect, timeout or switch, cancel work and terminate and reap the owned child when needed. CPU ASR uses a separate bounded lane after safe CUDA release. Test supervisor death, competing runners, disconnect, child failure and rapid restart with fake children before the measured switch. **P2R-01, P2R-05.**

### Manual acquisition batch

| Asset | Verified revision and remaining transfer |
|---|---|
| PyTorch and CUDA | **0 bytes** on the observed environment. Any missing asset requires a user-run checkpoint with verified wheel pins, bytes, destination and compatibility. See the [official CUDA wheel index](https://download.pytorch.org/whl/cu132/torch/). |
| Taraneh-WLarge | `876da71621f711fbd41e63310c166614caef0b31`, **6,176,134,390 bytes** for selected files. [Pinned manifest](https://huggingface.co/api/models/areffarhadi/Taraneh-WLarge/revision/876da71621f711fbd41e63310c166614caef0b31?blobs=true) |
| Mizan-v3-3B | `d7fd7e656d1388c5f1c96b4528b41e48a501b0fe`, **6,401,062,504 bytes** for the missing backbone. Release code, tokenizer, processor metadata and decision head are present. The estimate does not credit the partial blob. [Pinned manifest](https://huggingface.co/api/models/Nimruz/Mizan-v3-3B/revision/d7fd7e656d1388c5f1c96b4528b41e48a501b0fe?blobs=true) |
| Container images and CPU build | Recheck current caches and estimate missing image layers, BuildKit, apt, wheel and outbound proxy dependencies before any install, build or pull. Host uv offline settings do not constrain Docker subprocesses. Batch transfers above 1,000,000,000 bytes or unknown likely-large acquisitions into the manual checkpoint. |

Upper estimate for both models: **12,577,196,894 bytes**. The November 28 filesystem recheck found 33.21 GB available at the existing cache. Recheck capacity before acquisition. Check temporary and build filesystem capacity and RAM separately. Require **16 GB free** in the current cache or use a user-provided cache with that capacity. If the path changes, reuse the verified small Mizan files and recalculate the missing manifest before handing off commands. Keep caches outside the build context. All weights and any torch/CUDA downloads are user-run, regardless of size. The aggregate limit applies to all other acquisitions, including implicit downloads and any later conversion dependency. See the [runtime policy](02-runtime-and-download-policy.md). **P2R-10.**

The following commands are for the user after approval and the capacity check:

```bash
cd /home/roozbeh/programming/DL/customer-support-ai
support_hub=/home/roozbeh/.cache/huggingface/hub
df -B1 "$support_hub"

.venv/bin/hf download areffarhadi/Taraneh-WLarge \
  --revision 876da71621f711fbd41e63310c166614caef0b31 \
  --cache-dir "$support_hub" --max-workers 1 \
  README.md added_tokens.json config.json generation_config.json merges.txt \
  model-00001-of-00002.safetensors model-00002-of-00002.safetensors \
  model.safetensors.index.json normalizer.json \
  preprocessor_config.json special_tokens_map.json tokenizer_config.json vocab.json

.venv/bin/hf download Nimruz/Mizan-v3-3B \
  --revision d7fd7e656d1388c5f1c96b4528b41e48a501b0fe \
  --cache-dir "$support_hub" model.safetensors
```

Record and pause at the checkpoint until the user confirms completion. Resume by checking the resolved snapshot directories under `models--<owner>--<model>/snapshots/<revision>`, required files, shard index, LFS SHA-256 digests and pinned small-file identifiers. Check Mizan's head and release script, whose official pinned SHA-256 is `0e304cf7c6500e8bb59bef7e2afd2c6373f82596dfb3b57d1aa93c175e2dc3a3`. Review release code before import. Load verified local paths using `local_files_only=True`, `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`. Set offline controls before imports and deny runner egress. Run configuration, offline guard and exclusive resource tests before dependent work. **A02, A06.**

## Stages 2–5 · Implementation and focused verification

### Stage 2 · Taraneh and transcript

Extend `media.py` and the ASR seam. Verify the hash and size of the exact S3 bytes while spooling. Use bounded temporary storage, safe FFmpeg arguments, file-only inputs, size and duration checks, cleanup, mono 16 kHz, and timestamped Persian Whisper transcription. Begin with 30-second windows, short overlap and deterministic reconciliation. Preserve literal segment text, absolute millisecond coordinates, deterministic transcript-scoped IDs and the existing canonical U+0020 join. Normalize separately. Use unknown speaker, null unavailable confidence, and actual timestamp granularity. Use a versioned real-only no-speech transcript with empty text and segments. Bypass both model calls and open a call-level review. Store bounded partial results in separate fenced failure artifacts and prevent fan-out. Widen the real transcript bound for long supported audio and surface bound violations. Keep the diarization stage skipped.

Use CUDA FP16, batch one and bounded greedy decoding. Verify Persian and timestamp settings against the pinned processor and legacy forced decoder IDs. Detect missing coverage and decoder exhaustion. Distinguish load OOM from decode OOM. Release resources and retry once only when a change reduces allocations, since shorter waveforms can leave the padded encoder shape unchanged. Retain full coverage. If needed, try supported same-checkpoint INT8, then feasible INT4, and stop at the first intelligible, timestamp-valid result. Consider the author’s local CTranslate2 conversion only if required and compatible, subject to the acquisition gate. Use bounded FP32 CPU as a last resort. Record actual mode and fallback reasons. Focused checks: `tests/unit/test_part2_audio.py`, provider contracts and affected media tests. Reuse generated PCM for 8 kHz resampling, downmix, corruption, silence, cleanup, timeouts, boundaries, normalization and injected OOM ordering. **A03–A04, P2R-04, P2R-09.** [Pinned model card](https://huggingface.co/areffarhadi/Taraneh-WLarge/blob/876da71621f711fbd41e63310c166614caef0b31/README.md)

### Stage 3 · Mizan and decision contract

Use release `joint_schema_model.load_release_model` and native `systemone`. The loader forwards backbone kwargs, sets its own device map and loads a separate head. Its encoder can truncate state. Pass bitsandbytes NF4 with double quantization and BF16 compute, with FP16 compute only where BF16 is unsupported. Verify initialized `Linear4bit` NF4 state and nested quantization, actual device map and material backbone/head CUDA placement. Preserve the compatible dense output-embedding weight indexed by the native head and prove the head executes. The processor load does not inherit backbone kwargs. Fail on incompatible placement or unsupported loader behavior. Allow one shorter bounded OOM retry with explicit source coverage. Preserve the release's decision head and semantics. CPU, full-precision, GGUF and mock substitution do not satisfy this gate.

Use department definitions from the pinned policy snapshot. Ask a primary `choice` with no-complaint, other and insufficient-evidence outcomes, one independent `noul` per active department, and complaint, resolution and ambiguity questions. Use existing priority policy defaults. Count the complete untruncated native encoding including schema before inference. Pass the validated bound explicitly to SystemOne. Validate every expected question and finite native score and keep categorical choice separate from independent scores. Start with a configurable 4,096-token ceiling, subject to measured fit. Split long inputs by original segments and group questions if needed. Preserve segment coverage and send conflicts and incomplete coverage to review. Persist native and mapped scores, question schema, source IDs and uncalibrated status. Focused checks: `tests/unit/test_part2_mizan.py`, `tests/unit/test_part2_runtime.py` and provider contracts for native schemas, score validation, budgets, device guards and race/timeout handling. **A05–A06, A08, P2R-06, P2R-08, P2R-13.** [Pinned loader](https://huggingface.co/Nimruz/Mizan-v3-3B/blob/d7fd7e656d1388c5f1c96b4528b41e48a501b0fe/joint_schema_model.py)

### Stage 4 · GapGPT and shared result

Use one HTTPX client per text worker process, initialized after fork. Pin `https://api.gapgpt.ir/v1/chat/completions` and `qwen3.6-35b-a3b`. Use a dedicated opt-in default-deny CONNECT proxy allowing only `api.gapgpt.ir:443`. The text worker stays on internal networks and only the proxy has outbound connectivity. Pin and preflight the proxy dependency in Stage 1, then verify ACLs and TLS with an isolated stand-in. Use end-to-end TLS, explicit proxy configuration, disabled environment-proxy discovery, no redirects or hidden retries, bounded concurrency, input tokens, request/response bytes and a whole-stage deadline, and a versioned Persian prompt with untrusted source segments separated from instructions. Use strict prompt-based JSON and local validation, ignoring reasoning traces. Attempt 1 used a 900-token output cap. The final authorized synthetic request uses 8,192 tokens to allow for reasoning and grounded JSON. [Budget rationale and diagnostic fields](05-gapgpt-llm.md#costs-and-error-policy) Typical input uses one request. Authorized operational long inputs may use up to three segment windows and at most three sends per run including retries, with incomplete coverage or conflicts going to review. Reject unexpected department fields, unknown segment IDs, mismatched excerpts, duplicate JSON keys, malformed JSON, mismatched reported model and incomplete completion reasons. Resolve verified excerpts to original code-point coordinates locally. Only grounded summaries reach the summary projection.

Append a unique PostgreSQL reservation under the job and stage fence before each possible send. Use bounded window and attempt slots keyed by run, transcript, input and provider/prompt binding. Append a separate validated result under the fence after response, and reuse it across redelivery, partial-window failures and retries. Extraction and summary project that result and summary makes no outbound call. Unresolved sends consume their slot. Permit only explicitly retryable operational outcomes with remaining quota through the PostgreSQL retry owner. Authentication, configuration and unsupported-model errors are permanent. Withheld export, unusable evidence and incomplete coverage have explicit review dispositions.

Synthetic execution sends at most once per run and has no automatic live retry. Reserve first in a private, locked, crash-durable host ledger shared by all live sessions and launcher modes, outside Compose teardown. Both reservations must exist before send. Treat ambiguous reservations as spent. The default global cap is two attempts. After review the user authorized one additional request against the same pinned fixture, for a cumulative cap of three on the existing ledger. Test concurrent reservations, death before and after send, recovery after saving the result, ambiguous commits, manual retry, stack teardown and rejection once the authorized cap is reached.

Load a replacement `GAPGPT_API_KEY` securely into the opted-in text worker only. Require an isolated test project, explicit live flag and server-side recording SHA-256 allowlist. Default actual customer export to withheld and send it to human review. Require approved company policy and validated local minimization and redaction before enabling export. Preserve local original evidence and fail closed on redaction or mapping failure. Send only necessary segment text and opaque references. Recheck current authority before every reservation. Strip the key from the general launcher environment and keep secrets, raw customer text, reasoning and full responses out of diagnostics. Focused checks: `tests/unit/test_part2_gapgpt.py` with HTTPX MockTransport for URL/model, gating, request count, transport errors, validation, evidence and redaction. Exact model access awaits the live request. **A07–A08, A10–A11, P2R-02, P2R-03, P2R-11, P2R-13.** [GapGPT documentation](https://gapgpt.ir/platform-v2/docs/quickstart)

### Stage 5 · Workflow, provenance and routing

Pin `real-v1` and individual model/revision, prompt and relevant configuration identities at registration and reprocessing and retain existing `mock-v1` bindings. Retry uses the saved binding and successful artifacts. Reprocessing creates a new run and preserves history and same-call issue linkage. Replace the mock-only production guard with validation of explicit real mode while retaining existing security checks. Keep the three queues and existing PostgreSQL claims, heartbeats, fences, transactional outbox and commit semantics. Budget queue wait, transfer, loading, inference, windowing and cleanup under one real-stage deadline. Measure real-worker soft/hard limits with margin for cleanup and commit. Signal loss of the lease or cancellation to the runner and forbid additional paid reservations. Test that concurrent GPU waits do not indefinitely starve the independent extraction branch. Deploy compatible consumers first, drain mock work before enabling production real-only mode and retain a compatible consumer for draining accepted real runs in rollback. Real providers ignore fixture scenarios. Preserve mock timeout/fault settings. Verify cancellation, stale completion and producer/consumer compatibility.

Classify and extract independently from the same committed original transcript. For multiple or conflicting complaints, align using per-complaint Mizan decisions over original evidence and bounded neighboring context. Store call-level and per-complaint scores separately. Compatible single-complaint cases can reuse the call-level decision. Review ambiguous attribution, missing evidence or scores, disagreement, resolved issues, inactive departments, and poor alignment. Deduplicate clear overlap and review uncertain grouping. Complete an empty job without a ticket only when both complete branches agree there is no complaint. Withheld, invalid or incomplete extraction must reach review even with a no-complaint classifier outcome. Test that call-level reviews can be resolved. Enforce real review at the business-effect boundary until calibration and policy approval. Preserve `apply_route` checks, stable issue identity, ticket uniqueness and human review. Summary prose supplies presentation only.

Separate versioned metadata and auxiliary append-only artifacts from strict typed bodies, retaining legacy validation. Preserve prediction access and internal synthetic notifications. Reuse JSONB artifacts and bindings for runtime, models/revisions, device, precision, prompt, policy, timing, usage and source metadata. Correct hard-coded synthetic workflow and routing projections and distinguish mock provenance from synthetic test inputs using real models. No migration is planned. If a concrete storage invariant requires one, obtain review and test fresh install, upgrade from `0004_ticketing` and old artifacts. Extend existing pipeline and ticketing tests with typed providers for branch order, original input independence, shared response, no speech, per-issue alignment, unsafe evidence, export gating, paid reservation races, retries and stale commits. Reuse real Postgres, worker and OIDC fixtures for impacted concurrency and state checks. **A08–A11, P2R-04, P2R-05, P2R-07, P2R-08, P2R-13.**

## Stage 6 · Real verification, review and acceptance

Preflight loader, fixture, socket, approved egress and paid budget before the real E2E. Use a short GPU-only check first if loader evidence blocks integration. Use one isolated real session and the promised 5–15 second synthetic Persian recording with expected text. Prefer clear unresolved delivery and billing issues. Submit through authenticated Nginx and the existing API. Verify S3 source digest, durable registration, actual worker/broker progression, intelligible timestamped Taraneh output, independent original-transcript inputs, grounded Persian GapGPT output, one shared result and expected `NEEDS_REVIEW` without an automatic ticket. After ASR releases the GPU, use one warm Mizan instance for integrated classification and 2–3 short native requests covering clear logistics and finance. Assert plausible expected labels, finite typed scores and full material NF4 CUDA inference. The E2E request doubles as GapGPT smoke. Keep the second budgeted attempt for diagnosis and necessary re-verification.

Record model load and inference times, actual dtype/device, peak allocated and reserved VRAM after reset and synchronization, free VRAM, process memory and model switch with no overlapping GPU residency. If CPU ASR is necessary, capture the attempted GPU ladder and CPU timing and memory. Save sanitized synthetic outputs for offline tests. If infrastructure blocks E2E, standalone real checks can proceed with A12 unverified. **A04–A07, A12.**

Conduct independent code review of loader trust, GPU ownership, privacy, paid request fencing, original evidence alignment, retry and ticket compatibility. Fix findings and rerun affected tests. Use small offline targets and affected isolated test nodes during development, widening for common contracts, authorization, storage, migrations, queueing or retry changes. Extend the isolated launcher in place with `--focus` node selection and mutually exclusive `--live-ai` execution. Assert collection and ensure the ordinary smoke cannot send a request. Reuse existing fixtures. Run the complete quality and regression gate once on the reviewed candidate, preserving the clean E15 smoke. Run all applicable offline/non-paid tests against live local PostgreSQL, SeaweedFS, RabbitMQ/Celery, Redis, Keycloak and Nginx, including E01–E15, security, concurrency and resilience. The full gate includes Ruff lint and format, strict mypy, branch reporting, 85% application line coverage and 90% line coverage in each critical group. Unexpected skips fail. Opt-in GPU and paid cases are separately verified, with explicit deselection during offline verification. **A01, A12–A13, P2R-12.**

```bash
SUPPORT_LIBRARY_REGISTRY=public.ecr.aws/docker/library \
SUPPORT_KEYCLOAK_IMAGE=support-m02-keycloak:26.8.2-75b5c435a83b \
UV_OFFLINE=1 UV_NO_SYNC=1 make verify COMPOSE=docker-compose

# After secure fixture and key setup, using the planned live launcher option.
SUPPORT_LIBRARY_REGISTRY=public.ecr.aws/docker/library \
SUPPORT_KEYCLOAK_IMAGE=support-m02-keycloak:26.8.2-75b5c435a83b \
UV_OFFLINE=1 UV_NO_SYNC=1 uv run --locked --no-sync \
  python scripts/isolated_gate.py --compose docker-compose --live-ai
```

| Acceptance | Required evidence |
|---|---|
| A01 | Current targeted baseline and complete final Part 1 and Part 2 regression |
| A02 | Asset estimates, applicable manual checkpoints, confirmation, manifests and local-only checks |
| A03 | Unknown speakers, skipped diarization and no added diarization dependency |
| A04 | Intelligible real Persian ASR, valid timestamps and measured precision, memory and latency |
| A05 | Actual NF4 CUDA modules and placement, 2–3 native decisions and runtime measurements |
| A06 | Measured sequential GPU switch with exclusive residency |
| A07 | Exact live GapGPT URL/model, validated Persian evidence and no more than the explicitly authorized cumulative attempts |
| A08 | Independent original-transcript branches and a shared extraction/summary result |
| A09 | Per-complaint alignment, disagreement/no-complaint handling, active department checks and traceable review |
| A10 | Preserved successful artifacts, duplicate-safe effects, typed errors and verified fallback rules |
| A11 | No committed keys or real test exports, explicit authorization gate and sanitized logs |
| A12 | Authenticated real synthetic E2E on the existing infrastructure with durable final state |
| A13 | Test commands, counts and coverage, quality gates, limitations and Part 3 handoff |

Persist the actual evidence in the [handoff ledger](08-progress-and-handoff.md). After a reset read the plan, ledger and changed paths. Invalidate real evidence for changed model assets, dependencies, decoder settings, GPU lifecycle, prompt, schema, privacy or integration paths. Rerun an invalidated E2E within the remaining paid budget, or obtain approval for additional attempts. Rerun final regression for a changed candidate when the prior complete gate no longer applies. Report missing gates explicitly. After execution, update relevant ADRs, inputs and the final verification report with Part 3 handoff details.

## Milestone dependencies

Stage 0 is approved and complete. Stage 1 starts only on a new implementation instruction. Its exit gate is verified local assets, runtime compatibility, download guards, fake-child ownership tests and compatible worker transport. Stages 2 and 3 build on Stage 1 and must pass their focused contract checks before integration. Stage 4 transport and validation tests use stand-ins and can proceed independently of model inference once Stage 1 is cleared. Stage 5 requires the provider contracts and passes the affected live local workflow and security tests. Stage 6 requires the integrated path and explicit synthetic live setup. Gather mandatory real evidence at the first practical coordinated run and retain pending gates until measured. The documented manual checkpoint takes precedence over parallel work. See the [efficiency policy](09-execution-efficiency-policy.md).
