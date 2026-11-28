# Part 2 final verification

November 28, 2026. **Part 2 passed the approved synthetic acceptance gates.** The complete non-paid regression, real CUDA checks and reviewed synthetic GapGPT end-to-end test passed. The user authorized exactly one request beyond the original two. The cumulative three-attempt ledger is exhausted.

## Independent review disposition

| Finding | Correction and verification |
|---|---|
| CR-01 · Part 1 policy compatibility | Accept the existing catalog size and descriptive fields. Namespace native outcomes separately from department codes. Bound encoded requests before IPC. An over-limit classification returns insufficient evidence for review. |
| CR-02 · Negative clearance | Require complete native execution, agreement, sufficient categorical confidence and consistently low complaint, ambiguity and resolution signals for a no-complaint decision. Test conflicting or uncertain output and the confident negative path. |
| CR-03 · Synthetic export | Require an independently pinned SHA-256 at launcher preflight and at worker admission. A duration-valid unapproved WAV is rejected offline. Operational customer export remains withheld. |
| CR-04 · ASR overlap and downgrade | Merge adjacent coarse windows while retaining their source span and deduplicating matching overlap text. Conflicting decoder intervals surface an incomplete result. Only a complete fallback can temporarily become preferred. Test the ladder and partial outputs offline. The short real FP16 check passed. Long-recording throughput and hardware fallback precision remain unmeasured. |
| CR-05 · HTTP encoding | Request identity encoding, reject compressed or malformed bodies and bound streamed content. Focused tests cover bad gzip and oversized responses with typed, sanitized outcomes. |
| CR-06 · Dispatch and diagnostics | Check the PostgreSQL fence at dispatch, cancel in-flight requests when authority is lost, persist sanitized outcomes and preserve conservative host reservation semantics. Tested stale owners, revocation during a stalled response, failure diagnostics and result reuse. The separate crash windows around an actual paid invocation remain unverified. |
| CR-07 · Complaint alignment | Preserve original resolution status, mark uncertainty and retain per-pass native signals. Give complaint-specific classification bounded context from neighboring original segments and require correction for uncertain ticket proposals. Shared or overlapping original spans and same-title candidates with disjoint evidence trigger candidate-level review. Semantic paraphrases with distinct titles remain a reviewer responsibility. |
| CR-08 · Summary history | Preserve the grounded summary on ordinary approval and retain it after evidence correction only when the updated original spans support it. Verify complaint projection and history through an authorized HTTP review. |
| CR-09 · Input budget | Cap both the serialized input and a conservative UTF-8 token upper bound plus chat envelope allowance. Keep the known-good 8,192 output token cap and strict grounding. Exact-alias support for changing reasoning controls remains unverified. |
| CR-10 · Run bindings | Pin the corrected adapter and request versions for newly initiated real runs. Preserve mock bindings and fail visibly for unsupported historic real bindings. The runbook specifies draining active work on the matching release before switching. |
| CR-11 · GPU lifecycle | Shield bounded child-group cleanup from cancellation, wait for driver release before replacement, and serialize fallback selection. The cancellation regression and the affected real CUDA handoff passed. Process-tree behavior under abrupt supervisor death with arbitrary descendants remains unqualified. |
| CR-12 · Durability verification | Exercise both branch orders and the reservation race on PostgreSQL. Exercise real-mode prefork, RabbitMQ, outbox, OIDC and call-level review with stand-in ASR and forbidden inference/export on silence. Retain the Part 1 live resilience and linkage suite. A real-mode paid crash matrix and full real-mode multi-issue/reprocessing traversal remain unverified. |
| CR-13 · ASR acceptance | Replace the incidental lexical assertion with verification of meaningful Persian text, the order and missing delivery, valid original timestamps and actual model execution. The saved output replay and the affected real rerun passed. |
| CR-14 · Reproducibility | Check local images and the pinned apt layer before provisioning, save a candidate fingerprint, and document local startup, key-file handling and isolation. The missing-image guard and canonical cached path were exercised. Hosted CPU-only CI retains an explicit cold-run path, which the launcher rejects in protected modes. |

## Complete regression and infrastructure

The canonical `make verify COMPOSE=docker-compose` command exited **0**. The complete suite recorded **256 passed, 0 failed, 0 skipped** in **749.55 s**. It included 132 unit, 29 contract, 6 API, 10 security-directory and 79 integration tests. Markers overlap across files, with 14 security, 13 resilience and 19 end-to-end cases. The separate clean-install E15 invocation passed in 21.98 s with 255 deselected by the smoke marker. E15 ran again in the full suite and is counted once in the 256. The paid synthetic test is collected by its explicit launcher only. A04–A06 ran separately on actual CUDA.

The gate exercised E01–E15 against the isolated PostgreSQL database and migrations, SeaweedFS storage and authorization, RabbitMQ and Celery prefork workers, Redis, Keycloak OIDC and Nginx. It verified the existing mock upload-through-ticket workflow, restart recovery, broker interruption, stale writes, authorization and duplicate-safe effects. The Part 2 stand-ins exercised real-mode no-speech routing and PostgreSQL branch orders and paid reservation fencing without a live gateway call. The stack shut down. Ruff lint, Ruff formatting (146 files), mypy (49 source files) and diff whitespace checks all passed.

| Coverage group | Lines | Branches | Required line threshold |
|---|---:|---:|---:|
| Application | 4,700/5,314 (88.45%) | 1,029/1,450 (70.97%) | 85% |
| Auth | 231/251 (92.03%) | 47/62 (75.81%) | 90% |
| Routing | 373/405 (92.10%) | 131/166 (78.92%) | 90% |
| Workflow state | 255/270 (94.44%) | 54/72 (75.00%) | 90% |
| Idempotency | 353/386 (91.45%) | 87/120 (72.50%) | 90% |
| Outbox | 156/158 (98.73%) | 22/24 (91.67%) | 90% |

The candidate uses base commit `64814d0381b9d56be0b2355ad896013d692863c4` and uncommitted review fixes. Container image `sha256:ac25c0403162c3b85319c076218bb7a3742730b9c2f6b4c0bc72d9ab64e0dd2a` matched all 49 application Python files. All 107 files in the candidate manifest matched the checked workspace. Evidence is in `artifacts/part2-review-final-candidate.log` and `artifacts/support-test-70e0c206c2d52ce8/` (`candidate.json`, `coverage.json` and service observations).

## Verification commands and acceptance gates

Run the complete non-paid verification using the existing local infrastructure images and cached CPU dependencies.

```bash
SUPPORT_LIBRARY_REGISTRY=public.ecr.aws/docker/library \
SUPPORT_KEYCLOAK_IMAGE=support-m02-keycloak:26.8.2-75b5c435a83b \
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 UV_OFFLINE=1 UV_NO_SYNC=1 \
make verify COMPOSE=docker-compose
```

To reproduce the affected CUDA check, start the pinned runner with the [runtime guide](local-ml-runtime.md) and pass its socket.

```bash
.venv/bin/python scripts/part2_gpu_smoke.py \
  --audio /home/roozbeh/Downloads/shipping_support_v2.wav \
  --socket "$SUPPORT_ML_SOCKET_DIR/runner.sock"
```

| Gate | Evidence and scope |
|---|---|
| A01 · Part 1 compatibility | Passed the complete non-paid regression below, including historical mock contracts and actual infrastructure. |
| A02 · Acquisition | User-pinned Hugging Face assets and existing CUDA/runtime inventory validated. Infrastructure preflight confirmed local images and the pinned apt cache. No PyTorch, CUDA or model downloads. |
| A03 · Diarization | Unknown speaker role and unavailable confidence in the real transcript contract. The durable diarization stage is skipped. No diarization provider or new dependency. |
| A04 · Taraneh | Actual CUDA FP16 and semantic/timestamp gate passed on the approved short fixture. Representative maximum-duration and hardware fallback performance are unverified. |
| A05 · Mizan | Actual CUDA INT4 nested NF4 and two expected native decisions passed. |
| A06 · GPU handoff | Actual sequential switch and warm reuse passed. Cancellation and fallback ordering passed with stand-ins. |
| A07 · GapGPT | Passed on the reviewed candidate. The request used the pinned endpoint and `qwen3.6-35b-a3b`. HTTP 200, finish `stop`, and strict grounding passed. The response model echo was not retained. |
| A08 · Independent branches | Both branch orders and the shared-result reuse path exercised on PostgreSQL. The two-complaint stand-in verifies original-only context, shared summarization and distinct proposals. The reviewed live case independently classified and extracted from the same original transcript and persisted one shared extraction and summary result. |
| A09 · Alignment and routing | Offline tests cover classification and extraction uncertainty, original evidence, distinct per-complaint recommendations, department policy and durable authorized review. The reviewed live case aligned one logistics complaint and retained its grounded summary after approval. |
| A10 · Durability | Mock E01–E15 and real-mode offline checks cover prior artifacts, stale authority, one reservation, result reuse, no-speech review and duplicate-safe effects. No real paid crash matrix. |
| A11 · Privacy and access | Pinned fixture, isolated export and HTTP diagnostic safeguards tested. Resolved Compose config gives only the text worker the key and only the proxy an outbound network. The ordinary config has neither. Stand-in tests verify real-mode silence bypasses downstream providers. Operational export remains withheld. |
| A12 · Real synthetic E2E | Passed on the reviewed candidate with persisted original evidence and runtime, a shared result, zero automatic tickets, one human-approved ticket and durable `COMPLETED` state. |
| A13 · Quality and handoff | Passed Ruff lint, format, mypy and all line coverage thresholds. Hosted CI execution remains unverified. |

Focused checks included 174 host tests with zero skips and four tests on isolated live infrastructure with zero skips. The first focused live run exposed a missing socket-setting placeholder in the stand-in worker. Setting that test-only configuration exercised the actual real-mode dispatch path and passed the rerun. See `artifacts/part2-review-focused-live-recheck.log`.

## Real model and gateway evidence

Both snapshots were user-provisioned and digest-verified. The host was an NVIDIA RTX 3060 Laptop GPU with 6,144 MiB total VRAM, torch `2.15.0+cu132`, Transformers `5.24.1`, accelerate `1.16.0` and bitsandbytes `0.50.2`. The affected local GPU path was rerun once using the pinned 14,974 ms synthetic fixture. The initial and final provider checks used local assets and denied model-runner egress. The measurements and sanitized synthetic results are in `artifacts/part2-review-gpu-smoke.log`.

| Gate | Recorded result |
|---|---|
| Taraneh-WLarge `876da71621f711fbd41e63310c166614caef0b31` | CUDA FP16, 7.749 s load, 7.213 s infer, 3.365 GiB peak allocated and 3.414 GiB reserved by PyTorch. No fallback. One explicitly labeled whole-window bound at 0–14,973 ms. The transcript preserves the order and non-delivery and misrecognizes incidental wording. Word/character error rates and long-call/fallback throughput were outside this short measurement. |
| Mizan-v3-3B `d7fd7e656d1388c5f1c96b4528b41e48a501b0fe` | CUDA INT4 nested NF4 with 253 material CUDA Linear4bit modules, BF16 compute and native head verified. 15.198 s load, 1.049 s logistics inference and 0.343 s warm finance inference. Peak allocated/reserved 2.688/2.760 GiB. Native logistics and finance confidences were 0.9886 and 0.9053. No fallback. |
| Sequential shared GPU | Taraneh PID 339263 and 2,104 MiB free after ASR. Mizan PID 339439 and 2,776 MiB free after the switch. The warm finance request reused PID 339439. The runner fenced new residency on prior driver release. |
| GapGPT attempt 1 | Requested `qwen3.6-35b-a3b` for the approved synthetic fixture, HTTP 200, `gapgpt_incomplete`, one reservation, zero reusable results and no retry. The earlier diagnostic grouped malformed choice and incomplete completion. The exact reason was not retained. The job reached `NEEDS_REVIEW` with zero tickets. |
| GapGPT attempt 2 | Same requested model and fixture, HTTP 200, finish `stop`, 399 input and 3,045 output tokens including 2,918 reasoning tokens, 24.344 s. Reasoning and final content were separate. Strict JSON, schema and original evidence checks passed. The gateway's model echo was not retained. |
| Historical real E2E | One passed in 63.11 s on image `sha256:616c3d1fff9746fa8412c43ee11c6fa548840f4c5a69fbbc8c24c3aaeccdfdf0`. Authenticated upload stored the recording, independently classified logistics with Mizan NF4, wrote one shared extraction/summary, preserved original offsets and aligned logistics. The job entered review with zero automatic tickets. Synthetic approval created one open ticket and the durable job reached `COMPLETED`. |
| GapGPT attempt 3 | Authorized reviewed replay with the same fixture, HTTP 200, finish `stop`, 399 input and 3,111 output tokens including 2,974 reasoning tokens, 26.367 s. The final JSON and separate reasoning were present. No parse, validation or grounding errors. The ledger stores diagnostics without response or reasoning text. |
| Reviewed live E2E | Exit 0, **1 passed in 77.51 s**, image `sha256:6c7d405eb0572a6289983fea600c5b95eb7ada336172a8928fc0151d93eeb106`. The authenticated upload ran Taraneh CUDA FP16 and independently classified logistics with Mizan CUDA INT4 nested NF4, 253 modules and actual native head execution. One reservation and shared result produced a grounded complaint and summary tied to the original transcript. The run entered `NEEDS_REVIEW` with zero tickets and completed with exactly one open ticket after approval. The approved complaint revision retained the original grounded summary. |

Paid evidence is in `artifacts/part2-live-ai-seed-fix.log`, `artifacts/part2-live-ai-final-attempt.log` and `artifacts/part2-live-ai-final-observations.log`. The reviewed run is recorded in `artifacts/part2-reviewed-live-attempt-3-recheck.log`, with sanitized PostgreSQL state observations in `artifacts/part2-reviewed-live-attempt-3-states.log`. The host ledger contains three reservations and three settled attempts. The first startup for the reviewed replay stopped before reservation after reporting a Taraneh shard digest mismatch. Independent checks matched both pinned shard digests, and the second startup passed the unchanged integrity guard without downloading assets. The cause of the initial discrepancy remains unknown. The successful replay used CUDA FP16 Taraneh with 12.238 s load, 10.419 s inference and 3.365/3.414 GiB peak allocated/reserved, and persisted a whole-window timestamp bound.

The full offline run's coverage remains applicable to the behavior unchanged by the replay. Candidate manifests match the same base and package inventory. The only code and test differences were the cumulative cap (two to three) and its budget regression. The affected GapGPT suite passed 35 tests with zero skips, and lint, formatting and mypy passed again. For fixture identity and the opt-in secure launcher, see the [local runtime guide](local-ml-runtime.md).

## Remaining user actions and Part 3

No further user action or downloads are required for the approved synthetic Part 2 acceptance. The exhausted ledger stays in place and any future paid replay requires new authorization.

Part 2 is ready for Part 3 handoff through the existing durable artifact and human-review interfaces. Operational deployment remains a separate decision. Real automatic routing still requires calibration and business approval. Real customer export still requires company authorization and validated redaction, minimization and evidence mapping. Speaker diarization stays excluded, and the single-GPU lane serializes local model residency. Gateway idempotency across a crash after dispatch is outside the verified contract. The application conservatively charges such reservations and never automatically retries an uncertain paid call.
