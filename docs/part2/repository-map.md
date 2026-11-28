# Part 2 repository and test map

**APPROVED — READY FOR IMPLEMENTATION**

Root: `/home/roozbeh/programming/DL/customer-support-ai`. Baseline: `5a3a0513601605b8fe8dd7a47c4751525d8cd33f`. Paths below are relative to the repository root.

| Responsibility | Implementation and reuse | Existing tests and fixtures |
|---|---|---|
| Provider contracts and run bindings | `src/support_ai/providers.py` protocols, `Providers.mock_v1()`, typed artifacts; `settings.py`, `runs.py::start_run`, `registration.py`, `support_commands.py` | `tests/contract/test_providers.py`, `tests/unit/test_settings.py`, API bootstrap |
| Audio and originals | `media.py::inspect_audio`, `persistence/storage.py::ObjectStorage`, `pipeline.py::run_stage/persist`, `persistence/schema_v1.py` transcript and artifact tables | `tests/integration/test_media.py`, `test_registration.py::sample_audio`, `test_storage_qualification.py` |
| Durable work and joins | `pipeline.py::_advance`, `workflow.py::claim_stage/renew/finish`, `worker.py`, `publisher.py`, `events.py`; prefork audio, text and routing queues. The worker has 30/45-second soft/hard limits and renewal stops without signalling the active handler | `tests/integration/test_pipeline.py`, `test_worker.py::worker_stack`, `_db`, `_until`, broker, database and retry faults |
| Routing and access | `ticket_effects.py::apply_route`, `reviews.py`, `support_commands.py`, `catalog.py` pinned department definitions (baseline provider surfaces codes only), `support_views.py::get_predictions` synthetic access rules, `auth.py` | `tests/integration/test_ticketing.py::ticket_stack`, `test_identity.py::_browser_token`, `tests/security/test_oidc.py` |
| Verification | `compose.yaml`, `Makefile`, `scripts/isolated_gate.py`, `scripts/coverage_gate.py`, `.github/workflows/verify.yml` | `tests/integration/conftest.py::infra`, independent synthetic database/bucket/realm/vhost, E01–E15, smoke-first launcher, `tests/conftest.py` no-skip hook and coverage gate |
| Schema baseline | `migrations/versions/0004_ticketing.py` is the current head. JSONB bindings and artifacts support planned provenance and results. The app role has SELECT/INSERT only on artifacts and predictions under `0003_workflow.py`. Preserve strict body parsing in `pipeline.py::_model_body`. | Existing database and previous-artifact compatibility cases |

The base text worker uses the internal-only `data` network. The `Dockerfile` uses non-root UID 10001. The Part 2 overlays are `compose.local-ml.yaml` for the worker-only Unix socket and `compose.gapgpt-live.yaml` for the opt-in text-worker secret and fixed CONNECT proxy.

| Part 2 responsibility | Implementation | Focused evidence |
|---|---|---|
| Verified local assets, process ownership and transport | `src/support_ai/local_ml/{assets,isolation,ownership,wire,supervisor,child}.py`, `scripts/local_ml_runner.sh` | `tests/unit/test_part2_runtime.py`, non-root container socket check |
| Taraneh and native Mizan | `src/support_ai/local_ml/{asr,asr_contract,audio_worker,mizan,mizan_contract}.py`, `scripts/part2_gpu_smoke.py` | Audio and Mizan unit suites, measured sequential GPU evidence |
| GapGPT transport and paid state | `src/support_ai/{gapgpt,gapgpt_state}.py`, `deploy/gapgpt_proxy.py` | GapGPT offline/TLS suite, live PostgreSQL reservation and stale-owner check |
| Versioned orchestration and real acceptance | `src/support_ai/real_pipeline.py`, existing run/workflow/worker/ticket modules, `scripts/isolated_gate.py` | `tests/integration/test_part2_durable.py`, opt-in `tests/integration/live_ai_check.py` |

## Observed environment

Ubuntu 24.04 x86-64, Python 3.12.16 in `.venv`, uv 0.13.10, FFmpeg/ffprobe 6.1.1, Docker 29.6.0, standalone Compose 2.22.0. NVIDIA RTX 3060 Laptop GPU, 6,144 MiB, compute capability 8.6, driver 580.173.02, BF16 supported. Host nvcc is 12.0. Installed PyTorch `2.15.0+cu132` uses its CUDA 13.2 wheel runtime. Observed packages include Transformers 5.24.1, Accelerate 1.16.0, bitsandbytes 0.50.2, safetensors 0.8.0 and Hugging Face Hub 2.5.0.

Review observed 6,144 MiB total and 5,754 MiB free at query time, and 10,701,029,376 bytes available on the home filesystem. The host CUDA sum and NF4 double-quantization probe passed. NVIDIA toolkit sees the device; container passthrough was not exercised. Model weights and real inference remain pending. The current Hugging Face cache is `/home/roozbeh/.cache/huggingface/hub`. The exact model revisions and remaining bytes are in the [plan](implementation-plan.md#manual-acquisition-batch).

Pinned local images resolved through the public ECR library mirror and GHCR. The locally imported `support-m02-keycloak:26.8.2-75b5c435a83b` has recorded provenance in the [Part 1 progress log](../implementation-progress.md). Recheck cache before any build or pull.

## Evidence and navigation

The [handoff ledger](08-progress-and-handoff.md) records the current baseline and separates historical [Part 1 acceptance](../final-verification-report.md) from pending Part 2 checks. Use the [implementation plan](implementation-plan.md) for exact commands, the [decision record](architecture-decisions.md) for boundaries, and the [input register](user-inputs-required.md) for blockers. Update this map as paths or interfaces change. Resume with scoped reads and diffs per the [efficiency policy](09-execution-efficiency-policy.md).
