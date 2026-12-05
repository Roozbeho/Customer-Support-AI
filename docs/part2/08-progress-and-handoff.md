# Part 2 progress, download checkpoints and final verification

**PART 2 SYNTHETIC ACCEPTANCE PASSED · READY FOR PART 3 HANDOFF**

## Baseline and approval

- Repository baseline: `5a3a0513601605b8fe8dd7a47c4751525d8cd33f`. See the [repository and environment map](repository-map.md).
- Planning on 2026-11-28 ran the focused baseline at exit 0: 64 passed in 2.32 seconds, zero skips. See the exact command in the [plan](implementation-plan.md#stages-01--baseline-runtime-and-manual-checkpoint).
- The historical [Part 1 report](../final-verification-report.md) and local `artifacts/cr-verify.log` record 143 passes and zero skips, with 92.08% line coverage and passing critical thresholds. Hosted CI was unverified.
- Host CUDA tensor and NF4 double-quantization checks passed. Container passthrough, model inference, GapGPT and real E2E remain unverified. No service, dependency, model download or paid request was started during planning.
- See the [decisions](architecture-decisions.md) and [input register](user-inputs-required.md). The user chose to supply a local spoken Persian fixture and expected utterance. The user approved the reviewed plan on November 28, 2026 and directed that implementation remain paused.

## Milestone log
For each milestone append: date, revision, files modified, exact commands/exit status, test results/counts/skips, actual evidence paths, issues fixed, remaining blockers, acceptance result and next safe step. Do not fabricate results. Avoid secret or raw customer text in records. Use the approved plan and last checkpoint on resume.

| Stage | Status | Evidence |
|---|---|---|
| 0 Plan | APPROVED — READY FOR IMPLEMENTATION | Reviewed package saved and approved. Independent baseline passed. |
| 1 Runtime/download | Verified | User acquired both revisions. Verified checksums, offline isolation, ownership recovery and restricted socket across restart. |
| 2 Taraneh | Semantic and timing gate passed on the approved short fixture. | Real CUDA FP16 preserved the order and unresolved delivery with explicit coarse timing. Follow-up wording was partially garbled. Exact wording is outside Part 2 acceptance. |
| 3 Mizan | Real NF4 and sequential GPU checks passed | 253 initialized, nested NF4 CUDA layers and native head execution. Logistics and finance passed in the same warm process. |
| 4 GapGPT | Live extraction and summarization verified on the reviewed candidate. | Attempt 3 returned valid final content with separate reasoning. One result served extraction and summary. |
| 5 Integration | Live E2E passed. | The real pipeline preserved transcript evidence, aligned one logistics complaint, and opened a ticket after explicit reviewer approval. |
| 6 Final QA | Passed | 256 non-paid tests, all coverage gates and one reviewed real synthetic E2E. See the [verification report](final-verification-report.md). |

## Mandatory manual download checkpoint (repeat when needed)

**Stage 1 / DOWNLOAD VERIFIED**, recorded November 28, 2026 at HEAD `64814d0381b9d56be0b2355ad896013d692863c4`. Stage 0 is complete. The working tree started clean and the checkpoint changes agent guidance and Part 2 documentation.

- Focused baseline command below exited 0 with **64 passed in 1.94 seconds**, zero skips. No services were started.
- Host preflight used the project `.venv/bin/python` (Python 3.12.16), uv 0.13.10, FFmpeg/ffprobe 6.1.1, torch `2.15.0+cu132` with CUDA runtime 13.2, Transformers 5.24.1, Accelerate 1.16.0, bitsandbytes 0.50.2, safetensors 0.8.0 and Hugging Face Hub 2.5.0. On the RTX 3060 Laptop GPU (driver 580.173.02, capability 8.6, BF16 supported), a CUDA tensor sum and an NF4 double quantization and dequantization probe passed. The 4,096-value probe had CUDA tensors, nested NF4 state and mean absolute error below 0.1. At the preflight query 5,754 of 6,144 MiB were free and no compute apps were listed. New torch/CUDA transfer is **zero**.
- The pinned Hugging Face manifest metadata was rechecked using the URLs in the [approved acquisition batch](implementation-plan.md#manual-acquisition-batch). The Taraneh snapshot is missing and the selected files total **6,176,134,390 bytes**. Mizan's release script, configuration, processor, tokenizer and decision head are present locally. The release script SHA-256 matched. The backbone is missing and totals **6,401,062,504 bytes** before crediting any partial cache. The combined upper estimate is **12,577,196,894 bytes**.
- `df -B1 /home/roozbeh/.cache/huggingface/hub /tmp .` found **33,205,489,664 bytes** free on `/home` against the 16 GB allowance and **13,850,185,728 bytes** free on root for `/tmp`. Host RAM was 15,982,317,568 bytes total and 5,449,449,472 bytes available at query time. Recheck runtime headroom before inference.
- The selected Compose infrastructure images (public ECR mirror, SeaweedFS and imported Keycloak) and both pinned Dockerfile base images exist locally. Known missing transfer for these images is **zero**. BuildKit reports 21.63 GB of cache. Cache hits for a future candidate's apt and wheel steps and the future proxy dependency remain unverified. Re-estimate for the selected candidate before any build or acquisition. No Docker build or pull, package acquisition, model load or live API attempt occurred during preflight.

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 UV_OFFLINE=1 UV_NO_SYNC=1 \
  uv run --locked --no-sync pytest -q --require-no-skips tests/unit \
  tests/contract/test_providers.py tests/api/test_bootstrap.py tests/security/test_oidc.py
```

Run the [pinned user download commands](implementation-plan.md#manual-acquisition-batch) from the repository root using the installed `.venv/bin/hf`. The files go into the existing cache. This optional offline check verifies the large files and the Mizan release script against their pinned digests.

```bash
support_hub=/home/roozbeh/.cache/huggingface/hub
taraneh="$support_hub/models--areffarhadi--Taraneh-WLarge/snapshots/876da71621f711fbd41e63310c166614caef0b31"
mizan="$support_hub/models--Nimruz--Mizan-v3-3B/snapshots/d7fd7e656d1388c5f1c96b4528b41e48a501b0fe"
sha256sum --check <<EOF
19cf9ebd66d7307ab04fd766bd7bc706830919a109911f2234809563539d9747  $taraneh/model-00001-of-00002.safetensors
8416ede7e55692f0bf5adb7357f2d8eaee49e08d150120944ea19aafbb552303  $taraneh/model-00002-of-00002.safetensors
b40b1a58806f4c0eedd5155a2ea4aff6d08a7f3df48976023fdea9dcc3de0124  $mizan/model.safetensors
92984a101fa9615e0d4b5ea9eb1f77969320f42a43384177b5bbb9afb79f148d  $mizan/joint_head.safetensors
0e304cf7c6500e8bb59bef7e2afd2c6373f82596dfb3b57d1aa93c175e2dc3a3  $mizan/joint_schema_model.py
EOF
```

The user confirmed both downloads. The documented SHA-256 command passed for both Taraneh shards, the Mizan backbone, head and release script. The runner additionally verified exact sizes, pinned small-file identifiers, the Taraneh shard index and the allowlisted model view with `scripts/local_ml_runner.sh --hub /home/roozbeh/.cache/huggingface/hub --verify-assets`. No acquisitions occurred during implementation. An initial restart reported a digest mismatch for the first Taraneh shard. Independent GNU and Python SHA-256 checks matched the pinned digest, and both subsequent runner startups passed verification without reacquisition. Stage 1 socket evidence is in `artifacts/part2-stage1-socket.log` (initial access and denial) and `artifacts/part2-stage1-socket-recheck.log` (same non-root container accessed the restarted runner). The isolated image was cached at `sha256:2852b4aeaa8eb08fcd7c87434d729996c6e1ed39ae6d242ca3fb373854ee3169`. The Linux seccomp gate denied IPv4/IPv6 sockets and permitted Unix IPC. The fake-child gate covered competing owners, warm reuse, crashes, client cancellation, stale CUDA allocations and supervisor death.

### Focused implementation evidence

- Stage 1, `tests/unit/test_part2_runtime.py tests/contract/test_providers.py tests/unit/test_settings.py` with `--require-no-skips` passed 52 tests in 6.49 seconds. The runtime uses the existing host wheel inventory in `deploy/local-ml-constraints.txt`; its Compose overlay only mounts the socket for audio, text and routing workers.
- Stage 2, `tests/unit/test_part2_runtime.py tests/unit/test_part2_audio.py tests/contract/test_providers.py tests/unit/test_multipart.py` passed 53 tests in 7.75 seconds after bounding OpenBLAS threads for the host FFmpeg subprocess. Real FP16 executed on `shipping_support_v2.wav`, 14,974 ms, SHA-256 `9e004d3cfe0fa3e100f8204ffe53e57aa44361596a9a00816cb3b67f68d91290`. The pinned Whisper decoder returned EOS without a closing timestamp. The adapter now labels this audio span as a whole-window bound. The smoke assertion for the expected Persian word `پیگیری` failed. The transcript correctly included the order and the unresolved delivery. Evidence in `artifacts/part2-stage2-asr-quality.log` and the Stage 3 recheck.
- Stage 3, `tests/unit/test_part2_mizan.py` passed 11 tests after adapting the audit for Transformers 5.24.1, which omitted `hf_device_map` for this one-device load. The release was reviewed and loaded locally. The audit verifies all parameters including the dense embedding and actual NF4 quantization state on CUDA. The hardware run verified both expected decisions, 253 CUDA Linear4bit layers and native head execution. The combined smoke command exited 1 on the remaining ASR word assertion. The local GPU outcomes are in `artifacts/part2-stage3-gpu-recheck.log`.
- Stage 4, `tests/unit/test_part2_gapgpt.py` passed 13 tests in 0.99 seconds with HTTPX stand-ins, the fixed proxy allowlist and racing synthetic budget reservations. No paid request has been sent.
- Stage 5, `tests/unit tests/contract/test_providers.py tests/api/test_bootstrap.py tests/security/test_oidc.py` passed 107 tests in 8.95 seconds under `HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 UV_OFFLINE=1 UV_NO_SYNC=1`, with zero skips. Mypy passed 49 source files. `artifacts/part2-stage5-host-focused.log` has the results. Live pipeline, media and ticket regression and end-to-end checks are tracked separately.
- Updated host focused regression passed **108 tests in 8.52 seconds** with zero skips. A subsequent targeted run of GapGPT, Mizan and settings passed **41 tests in 1.11 seconds** after adding ambiguous-overlap review and permanent error handling. Global Ruff lint, format check, mypy (49 files) and `git diff --check` passed. Final focused host log is `artifacts/part2-stage5-host-final-focused.log`.
- The no-network canonical build failed before starting services because its apt step did not reuse the default-network cache key. An offline cached CPU runtime with the current source overlaid passed E15 and **26** live branch-join, media and ticketing tests, zero skips, in **136.89 seconds**. Log `artifacts/part2-stage5-live-cached.log`, image `sha256:239f56bbe19a2cf8800c62c3f8d9c6f31701cc499c005a789298fe175b35b4ed`. The backend lock and build dependencies were unchanged.
- The subsequent canonical build reused the pinned apt layer and CPU dependency cache. It passed E15 and **one** focused live test in **5.37 seconds** for the PostgreSQL reservation race, stale-owner rejection, result reuse and no-speech review. The explicit test path was `tests/integration/test_part2_durable.py` with `scripts/isolated_gate.py --compose docker-compose --focus`. Log `artifacts/part2-stage5-durable.log`, image `sha256:60b5d068fe608511a584c87299eef13835185defa795e88a014f8c86838630db`. Both stacks shut down. No model or CUDA assets were acquired by either build.
- The Compose live configuration gives only the proxy an outbound network and only the text worker the key mount. A TLS-validating local stand-in passed through the CONNECT tunnel. The actual gateway, external routing and isolated paid E2E remain unverified.

## Runtime measurements
| Check | Target / actual | Load seconds | Inference seconds | Peak allocated/reserved GiB | Other evidence / status |
|---|---|---|---|---|---|
| Taraneh CUDA FP16 | RTX 3060 Laptop, FP16 | 8.477 | 6.902 | 3.365 / 3.414 | Whole-window evidence at 0–14,973 ms. Order and non-delivery recognized. Follow-up term assertion failed. |
| Taraneh CUDA quantized (only if needed) | FP16 fit | — | — | — | Fallback ordering tested offline. |
| Taraneh CPU (only if needed) | FP16 fit | — | — | N/A | Fallback ordering tested offline. |
| Mizan NF4 CUDA | RTX 3060 Laptop, BF16 compute | 12.642 | 1.369 logistics, 0.351 finance | 2.688 / 2.760 | 253 initialized nested NF4 Linear4bit modules, native head ran, logistics 0.9877 and finance 0.8808 primary confidences. |
| Sequential ASR→Mizan | Actual | — | — | — | PID 226271 and 2,104 MiB free after ASR, then PID 226442 and 2,776 MiB free after Mizan. Warm second request retained PID 226442. Recovery guards verified previous CUDA ownership before launching the new child. |
| GapGPT Qwen | `qwen3.6-35b-a3b` | N/A | 24.344 seconds including transport | N/A | Attempt 2 returned HTTP 200 and `stop`. 399 input and 3,045 output tokens, including 2,918 reasoning tokens. Separate reasoning and final content were both present. |

Record GPU total/free memory and process memory where possible, actual runtime/precision/revision and fallback reasons. Distinguish PyTorch allocator statistics from total VRAM. Use a short synthetic or non-sensitive utterance; no claimed WER/accuracy from tiny smoke tests.

## Live API budget ledger
The original cap was two attempts across all sessions. The user authorized one additional attempt for the reviewed candidate using the same approved synthetic fixture. Count failed or uncertain attempts against the cap. The preserved host ledger confirms **three reservations and three settled attempts**. That authorization was exhausted. On November 30, 2026, the user approved 20 additional paid requests for isolated synthetic testing, raising the cumulative limit to 23 on the same ledger.

| Attempt | Fixture and requested model | Result | Evidence |
|---|---|---|---|
| 1 | `shipping_support_v2.wav`, pinned fixture digest above, `qwen3.6-35b-a3b` | HTTP 200, `gapgpt_incomplete`. The original check grouped a malformed choice and any missing or non-`stop` finish reason under that code. Exact termination reason, token usage and request latency were not recorded. No retry. | Host ledger and `artifacts/part2-live-ai-seed-fix.log`. |
| 2 | Same fixture digest and model, prompt `persian-extractive-v2`, `max_tokens=8192` | HTTP 200, finish `stop`, valid final JSON and grounded projection. 399 input tokens, 3,045 output tokens and 2,918 reasoning tokens. Separate reasoning present. No parsing, schema or grounding errors. | Host ledger, `artifacts/part2-live-ai-final-attempt.log` and `artifacts/part2-live-ai-final-observations.log`. |
| 3 | Same pinned fixture and exact model, reviewed transport and run bindings | HTTP 200, finish `stop`, grounded extraction and summary, 26.367 s. 399 input tokens, 3,111 output tokens and 2,974 reasoning tokens. Separate reasoning and final content present. | Host ledger and `artifacts/part2-reviewed-live-attempt-3-recheck.log`. |
| 4 | Same pinned fixture and model, cumulative cap 23 | HTTP 200, finish `stop`, 29.553 s. The E2E test verified a grounded persisted summary, one shared response and one ticket after review. 19 attempts remain. | Host ledger and `artifacts/part2-live-attempt-4-cached.log`. |
| 5 | Same pinned fixture and model, prompt `persian-extractive-v3`, authorized synthetic browser upload on December 3, 2026 | HTTP 200, finish `stop`, 24.748 s. One shared result produced four grounded call highlights, displayed after mobile reload. The durable check verified original transcript offsets, NF4 classification, one reservation and one ticket after review. The ledger contains five reserved and five settled attempts. | Host ledger and `artifacts/support-test-024fc435e5352b12/follow-up-live.log`. |
| 6 | December 5, 2026, user-requested standalone API check using the documented synthetic Persian sentence, `qwen3.6-35b-a3b`, and `persian-extractive-v3` | HTTP 200, finish `stop`, 15.626 s. The application client validated one grounded highlight and one complaint. Usage was 485 input tokens and 1,512 output tokens, including 1,349 reasoning tokens. Six attempts reserved and settled. 17 remain under the cumulative cap of 23. | Host ledger and `artifacts/gapgpt-api-smoke.b0JIv1.log`. |

For the December 5 check, the isolated end-to-end launcher stopped before any paid reservation because the running local ML supervisor held the GPU ownership lock. The standalone check used the application HTTP client and the existing host-allowlisted CONNECT proxy on loopback. It sent only the documented synthetic Persian sentence. The running text worker was in development mode with the isolated live binding absent, so its export gate withheld uploaded transcripts before HTTP. The focused GapGPT unit suite passed 39 tests with zero skips. Evidence for the launcher preflight is in `artifacts/gapgpt-api-recheck.9Zge8F.log` and `artifacts/support-test-143d9c3a3c24669e/runner.log`.

Later on December 5, one approved synthetic browser upload used the new customer export binding in isolated project `support-test-56e1f1e8aeaf0e0f`. It reused the existing GPU supervisor. GapGPT returned HTTP 200 with `stop` in 24.384 s. PostgreSQL recorded one operational reservation and one result. Three highlights survived browser reload. Taraneh ran on CUDA FP16 and Mizan reported native NF4 double quantization. One PostgreSQL observation recorded classification and extraction both running with the GapGPT reservation already written. The operational send uses its own PostgreSQL accounting. The synthetic host ledger remains at six reserved and settled attempts. [Live browser log](../../artifacts/gapgpt-customer-live-complete.Pnsjbo.log) · [Queue observation](../../artifacts/support-test-56e1f1e8aeaf0e0f/concurrency-observation.log)

On November 30, 2026, the offline canonical image build stopped before reservation because the Debian snapshot could not resolve and FFmpeg was unavailable. The explicit cached-runtime live launcher reused the reviewed image with a current source overlay and isolated project `support-test-7254c9153644aaee`. The live test passed in 73.68 seconds. Focused offline pytest passed 51 tests with zero skips. Ruff lint, Ruff format, mypy and diff checking passed. The canonical build for this change remains unverified.

The first launcher invocation stopped at the synthetic seed guard with an empty paid ledger. The launcher now sets mock mode only in the one-off seed container. The serving API and workers retain the real binding. The state directory was tightened to mode `0700`. The key file was already mode `0640`. Key contents were not inspected by the operator.

The live test ran on project `support-test-856571e408f69026` with image `sha256:cd434e5afa4f9eb7cdea0b566470077c7edeca71353c8ac87254e069c4a45306`. The database showed a validated source, successful transcription, logistics classified with NF4 double quantization, one GapGPT reservation, zero reusable results and no summary. The job reached `NEEDS_REVIEW` with `extraction_incomplete` and zero tickets. The E2E test exited 1 in 63.13 seconds on the missing result and summary. The stack shut down.

Future failures classified as `length` or `content_filter` now have separate sanitized outcome codes. The decoder still requires `stop`. The launcher and diagnostics passed Ruff and mypy, and the GapGPT focused unit suite passed 16 tests with zero skips. This diagnostics change has offline evidence only.

Attempt 2 preflight found no retained raw response for attempt 1. The earlier failure occurred before final-content, JSON and schema checks. Its exact cause remains unknown. The public GapGPT quickstart did not establish support for model-specific thinking or structured-output request flags. The Qwen model card documents thinking by default. The final request used a larger bounded token and response budget and a concise evidence instruction. The required schema, exact original-evidence grounding and `stop` completion gate stayed in force. The successful response used more tokens than the previous 900-token cap. Its separate reasoning field was observed through a presence flag only. [Qwen model card](https://huggingface.co/Qwen/Qwen3.6-35B-A3B) [GapGPT quickstart](https://gapgpt.ir/platform-v2/docs/quickstart)

The [live launcher command](local-ml-runtime.md#paid-synthetic-verification) ran the second E2E on `support-test-5e066e8279de5c08` with image `sha256:616c3d1fff9746fa8412c43ee11c6fa548840f4c5a69fbbc8c24c3aaeccdfdf0`. It exited 0 with **1 passed in 63.11 seconds**. The test verified the input digest, independently persisted Mizan logistics/NF4 classification, one shared GapGPT artifact, one complaint with original transcript offsets and a grounded persisted summary, and a logistics alignment proposal. It observed `NEEDS_REVIEW` and zero automatic tickets before synthetic reviewer approval. After approval, one ticket was open and the durable job reached `COMPLETED`. The success did not require any additional paid request or standalone GPU rerun.

Preflight offline verification passed **65 tests in 1.13 seconds**. The post-E2E focused command `.venv/bin/pytest -q --require-no-skips tests/unit tests/contract/test_providers.py tests/api/test_bootstrap.py tests/security/test_oidc.py` ran with the Hub, Transformers and uv offline and produced **114 passed in 8.67 seconds**. Global Ruff lint, Ruff format check, mypy and `git diff --check` passed.

## Final verification
For A01–A13 from test plan record actual command/evidence, expected vs observed result, passed/failed/skipped/unverified. Report actual unit/contract/integration counts, targeted baseline and complete final Part 1 + Part 2 offline regression results (including required infrastructure suites), real model checks, global lint/type/format/required coverage, real E2E status. List exact reproduction commands and actual config paths. Include user inputs: replacement API key via secure env, manual downloads if pending, audio fixture if needed, GPU/permissions, authorization for external transcript processing, routing policies and calibration. Record known limitations (no diarization, one GPU concurrency, model quality not validated at scale, external dependency, paid call idempotency limits). Document Part 3 handoff, real provider interfaces, operational configuration and remaining privacy/security requirements.

Historical independent-review verdict on November 28, 2026. **Changes were required before final acceptance.** The [review report](code-review.md) records 14 findings and provisional A01–A13 dispositions. The main blockers are valid Part 1 policy compatibility, ambiguous negative clearance, independent synthetic fixture approval and ASR overlap/fallback behavior. No application code was changed during review.

The reviewer ran the offline focused regression with zero skips, observed 114 passes in 8.22 s and passed Ruff lint, Ruff format check, mypy and diff checking. Ordinary collection found 194 tests. All 49 application Python files matched their cached real E2E image copies. Read-only checks matched the synthetic audio digest and confirmed two reserved and settled paid attempts. Prior hardware logs and real E2E observations support the short-fixture Taraneh, native NF4 Mizan, sequential GPU switch, shared GapGPT result and human approval evidence. The logistics complaint reached review because real automatic routing is intentionally disabled pending calibration and policy approval.

The short Taraneh fixture satisfies functional acceptance evidence. It preserves the order and unresolved delivery, produced a non-empty Persian transcript with a labeled whole-window bound, and supported the downstream classifier and grounded extraction. The existing lexical test failed on the incidental follow-up term. Replace that assertion with semantic, timestamp and actual-provider checks. Document garbled wording as a quality limitation and defer WER/CER.

## Review fixes and verification

The [Part 2 verification report](final-verification-report.md) records CR-01 through CR-14 and dispositions for A01–A13. The independent review above is retained as the historical record.

The final canonical non-paid gate exited 0 with 256 passed, 0 failed and 0 skipped, plus the separate passing clean-install smoke. The actual local stack verified E01–E15, integration, security, resilience and end-to-end behavior. Ruff lint, formatting and mypy passed. Application line coverage was 88.45% and branch coverage was 70.97%. All five critical groups exceeded the 90% line gate.

An affected local-only CUDA rerun passed A04–A06. The approved 14,974 ms shipping fixture preserved the order and undelivered shipment, with a 0–14,973 ms whole-window bound. Taraneh ran on CUDA FP16 without fallback. Mizan executed its native head with 253 material CUDA INT4 nested NF4 modules and produced the expected logistics and finance decisions. Recorded PIDs show exclusive sequential residency. The earlier saved ASR result also passed against the approved semantic and timestamp criteria. See `artifacts/part2-review-gpu-smoke.log` for the measured timings and allocator statistics.

A07 and A12 passed on the reviewed candidate after explicit authorization. The first launcher startup stopped before paid reservation after reporting a Taraneh digest mismatch. Independent checksum checks verified both cached shards. The retried startup passed the original integrity checks and the real synthetic test exited 0 with one pass in 77.51 s. The reviewed live candidate differed from the full offline candidate only in the cumulative attempt cap and its regression test. The 35-test affected GapGPT suite and global static gates passed.

The live run persisted CUDA FP16 Taraneh, independent CUDA INT4 NF4 logistics classification, one shared grounded extraction and summary, and exactly one ticket after review. The summary survived approval, and PostgreSQL reached `COMPLETED`. All three authorized attempts are spent. Operational customer export and real automatic routing remain withheld.

On November 30, 2026, a reported launcher startup again stopped at a Taraneh first-shard digest mismatch. An independent `sha256sum` of Hub blob `4e2ad652cd0828571e73d77215019340bb17377c43bece557d122acba438294e` matched the pinned SHA-256 `19cf9ebd66d7307ab04fd766bd7bc706830919a109911f2234809563539d9747`. At recheck the pinned snapshot linked to a repo-local blob with the latter filename. On HEAD `9daaabb` with existing worktree edits, `scripts/local_ml_runner.sh --hub /home/roozbeh/.cache/huggingface/hub --verify-assets` exited 0. The same launcher with `--project-dir /run/user/1000/support-ai/synthetic --worker-gid 1000 --gpu-index 0` created the expected listening Unix socket with mode 0660 and exited 0 on SIGTERM. The original mismatch remains unexplained. No downloads, inference or paid requests occurred.

## Repository map and next action

Use the [repository map](repository-map.md) and [final verification report](final-verification-report.md) for handoff. Part 2 is ready for Part 3 handoff using these verified interfaces. Reuse valid verification evidence and check the cumulative ledger before any paid replay.

## Verification evidence index (append concise rows)
| Gate/test ID | Exact command / exit / counts | Candidate identity + relevant input/config/runtime/asset revision | Evidence path | Valid / invalidated / blocked; reason |
|---|---|---|---|---|
| Focused Part 1 baseline | Plan command, exit 0, 64 passed, 0 skipped | Commit above, local Python 3.12.16 and uv 0.13.10 | Planning terminal result | Valid for baseline only |
| Independent review baseline | Command below, exit 0, 55 passed in 1.40 seconds, zero skips | Part 1 HEAD above, provider contracts/settings/OIDC | Independent architecture review | Baseline only |
| Host CUDA/NF4 preflight | Tiny tensor sum and NF4 double-quantization on CUDA passed | RTX 3060 Laptop GPU and installed wheel stack, see repository map | Planning terminal result | Preflight only |
| Current focused Part 1 baseline | Checkpoint command above, exit 0, 64 passed in 1.94s, zero skips | `64814d0381b9d56be0b2355ad896013d692863c4`, pre-edit tree, Python 3.12.16, uv 0.13.10 | Stage 1 checkpoint above | Valid for current baseline |
| Current host CUDA/NF4 preflight | CUDA sum and NF4 nested quantize/dequantize passed, exit 0 | RTX 3060 Laptop GPU, torch `2.15.0+cu132`, bitsandbytes 0.50.2 | Stage 1 checkpoint above | Runtime preflight only. A05/A06 pending. |
| Pinned local snapshots | User confirmed downloads, SHA-256 and offline runner checks exited 0 | Both pinned revisions and shard index | Stage 1 checkpoint above | A02 asset path verified |
| Native NF4 and GPU handoff | Both native decisions passed in one warm run. Combined script exited 1 on ASR detail. | Verified revisions, CUDA 13.2 runtime, RTX 3060 Laptop | `artifacts/part2-stage3-gpu-recheck.log` | A05/A06 exercised and passed. A04 short-fixture function verified under revised criteria. |
| GapGPT and real E2E | Live launcher exited 0, 1 passed in 63.11 seconds | Final-attempt image and fixture identified above | `artifacts/part2-live-ai-final-attempt.log` and locked host ledger | Historical pre-review pass. |
| Independent implementation review | Focused pytest exited 0 with 114 passed in 8.22 s and zero skips. Static gates passed. | Working tree at `64814d0`, 49 source files match the recorded E2E image | [Independent report and commands](code-review.md#scope-and-independent-evidence) | Findings open. No paid calls or model reloads. |
| Focused review fixes | Host checks, 174 passed. Isolated E15 and four focused live tests passed with zero skips. | Fake model fault injection, actual PostgreSQL/RabbitMQ/Celery/OIDC and pinned synthetic digest guard | `artifacts/part2-review-focused-live-recheck.log` | Passed |
| A04–A06 after review fixes | GPU smoke exited 0. Saved output also passed semantic replay offline. | RTX 3060 Laptop, pinned local snapshots, CUDA FP16 Taraneh and INT4 nested NF4 Mizan | `artifacts/part2-review-gpu-smoke.log` | Passed for exercised short fixture and warm handoff |
| Final complete non-paid regression | `make verify COMPOSE=docker-compose`, exit 0, 256 passed, 0 failed, 0 skipped. E15 separately passed, 255 deselected only in smoke. | Image `sha256:ac25c0403162c3b85319c076218bb7a3742730b9c2f6b4c0bc72d9ab64e0dd2a`, 49 of 49 installed application files match | `artifacts/part2-review-final-candidate.log` and `artifacts/support-test-70e0c206c2d52ce8/coverage.json` | Passed including 88.45% line, 70.97% branch and all critical line gates |
| A07/A12 after review fixes | Isolated paid launcher, exit 0, 1 passed, zero skips in 77.51 s | `support-test-a2f971fa78da3ea7`, image `sha256:6c7d405eb0572a6289983fea600c5b95eb7ada336172a8928fc0151d93eeb106`, same pinned fixture | `artifacts/part2-reviewed-live-attempt-3-recheck.log`, `artifacts/part2-reviewed-live-attempt-3-states.log` and locked host ledger | Passed. Three authorized attempts consumed. |

Record test impact and any valid reused inference evidence here, with justification and actual log path. Include the next unverified gate and scope of next file reads. Store full logs outside agent context if needed, do not copy large outputs or secrets into this file. On resumption consult the ledger and verify changed files/config/environment; no repeat downloads, full-repository scans, model reloads or tests merely due to session reset. Preserve earlier evidence and never overwrite this file with the initial template. Follow `09-execution-efficiency-policy.md`.

For any missing torch/CUDA or model-weight artifact, use the manual checkpoint regardless of size. Other acquisitions exceeding 1 GB total/individual or with unknown likely-large transfer also require a checkpoint. Never discard existing progress or reset paid attempts when updating this template.

### Historical independent architecture review command

```bash
PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 UV_OFFLINE=1 \
  uv run --locked --no-sync pytest -q -p no:cacheprovider --require-no-skips \
  tests/contract/test_providers.py tests/unit/test_settings.py tests/security/test_oidc.py
```

Review observed 6,144 MiB total and 5,754 MiB free GPU memory and verified the cached Mizan loader SHA-256 recorded in the plan. No Part 2 implementation, real verification or acquisition began during review or documentation finalization.
