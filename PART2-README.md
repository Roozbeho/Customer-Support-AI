# Customer Support AI — Part 2

This repository contains the Part 2 implementation and its historical instruction pack. Extract into the **existing Part 1 repository root**, not a new project. It uses separate `docs/part2/`, `prompts/part2/`, `PART2-README.md` and `AGENTS-PART2-ADDENDUM.md` paths so that the existing Part 1 README, AGENTS.md and documentation are preserved. If these Part 2 paths already exist, review/merge rather than blindly overwrite. Commit or otherwise snapshot Part 1 before new implementation; preserve unrelated user work. Do not include secrets in Git.

## Version 2: mandatory execution efficiency

All 16 previous instruction files have been revised and a seventeenth file, `docs/part2/09-execution-efficiency-policy.md`, defines the cross-phase execution rules. Read it in every mode. Reuse Part 1 tests, inspect relevant code after one discovery, checkpoint progress, avoid redundant model loads and run focused tests during implementation. The complete applicable Part 1 + Part 2 offline regression suite and global quality checks remain mandatory at final acceptance, as do real GPU/API/E2E checks. All new torch/CUDA and model-weight downloads are manual regardless of size; the original 1 GB limit still applies to other acquisitions. No trade-off in correctness, security or acceptance criteria.

## Workflow

1. Open Codex in the existing repository root, select Plan Mode and send:

   `Read existing AGENTS.md and Part 1 documentation, AGENTS-PART2-ADDENDUM.md, and all files in docs/part2/. Follow prompts/part2/01-planning.md. Inspect the actual repository and GPU environment. Plan only, no code or downloads. Wait for approval.`

2. Prefer a fresh agent/session in Plan Mode with the actual proposed plan:

   `Follow prompts/part2/02-plan-review.md. Independently review the actual proposed Part 2 plan against the existing repository and all requirements. Revise it and wait for approval.`

3. Approve the revised plan explicitly. Switch to Agent/implementation mode:

   `The revised Part 2 plan is approved. Follow prompts/part2/03-implementation.md. Persist the approved plan, implement stage by stage, test real models, and stop before any new torch/CUDA or weight download and any other acquisition over 1 GB or unknown likely-large. Follow the efficiency policy and save progress.`

4. If Codex stops for a manual torch/weight or other large download, execute the precise commands it provides yourself in the correct environment, with progress visible. When finished send:

   `I completed the manual download/install described in the last checkpoint. Follow prompts/part2/04-resume-after-download.md. Verify local assets and resume from the last unverified milestone without redownloading.`

   Repeat only if needed. If a new session is required, keep approved plan and progress file in the repository.

5. Review with an independent agent: `Follow prompts/part2/05-code-review.md. Review the implementation and run focused offline tests; do not make extra paid API calls.`

6. Fix and verify: `Follow prompts/part2/06-fix-final-verification.md. Resolve findings, run focused retests then the full applicable final regression and quality gates, verify real inference evidence, and complete the Part 2 report.`

## Verification and secret setup

Use the isolated non-paid acceptance gate with the existing CPU image and build caches:

```bash
SUPPORT_LIBRARY_REGISTRY=public.ecr.aws/docker/library \
SUPPORT_KEYCLOAK_IMAGE=support-m02-keycloak:26.8.2-75b5c435a83b \
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 UV_OFFLINE=1 UV_NO_SYNC=1 \
make verify COMPOSE=docker-compose
```

The launcher checks the local images and pinned apt build layer before it builds. A cold-cache checkpoint requires the approved acquisition procedure. The non-paid gate starts no GapGPT proxy and receives no GapGPT key.

The host runtime, separately approved synthetic fixture, opt-in launcher and worker-only key-file mount are documented in the [runtime guide](docs/part2/local-ml-runtime.md). All three authorized requests are spent. The reviewed synthetic end-to-end test passed. Operational customer export stays withheld. The [final verification report](docs/part2/final-verification-report.md) and [progress ledger](docs/part2/08-progress-and-handoff.md) record the accepted synthetic result and remaining operational limits.

## File guide

`docs/part2/01-specification.md`: scope and fixed decisions; `02-runtime-and-download-policy.md`: mandatory pause/6 GiB GPU; `03-taraneh-asr.md`: GPU-first ladder and tests; `04-mizan-int4.md`: exact user loading approach, real INT4 CUDA and decisions; `05-gapgpt-llm.md`: official API integration and minimal tests; `06-pipeline-integration.md`: existing durable pipeline and original evidence; `07-implementation-and-test-plan.md`: milestones/gates; `08-progress-and-handoff.md`: checkpoint and actual verification template. `09-execution-efficiency-policy.md`: mandatory manual downloads, scoped inspection, evidence reuse and full final regression. Six task prompts in `prompts/part2/` correspond to the workflow above. The addendum is merged after planning approval rather than overwriting AGENTS.md.

## Documentation references

- GapGPT quickstart: https://gapgpt.ir/platform-v2/docs/quickstart — OpenAI-compatible endpoint and chat completion example verified on 2026-11-28. The reviewed synthetic end-to-end run passed with the requested Qwen alias.
- Mizan: https://huggingface.co/Nimruz/Mizan-v3-3B — Official typed decision API and release loader. The pinned release ran on CUDA with actual INT4 NF4 modules and native decisions. Production score calibration remains open.
- Taraneh: https://github.com/areffarhadi/persian-asr — The author repository identifies the Whisper-large-v3 derivative and the pinned weights used for the actual CUDA FP16 run. https://huggingface.co/areffarhadi/Taraneh-WLarge
- PyTorch installation: https://pytorch.org/get-started/locally/ — select actual compatible wheel only after environment inspection.

## Resuming an interrupted session (not necessarily a download)
Send: `Read AGENTS.md, the Part 2 addendum, docs/part2/09-execution-efficiency-policy.md, the approved Part 2 plan and docs/part2/08-progress-and-handoff.md. Inspect current changes and verify the last checkpoint. Resume the next unverified milestone with focused reads and tests; do not repeat completed work without evidence of invalidation. Preserve mandatory final regression and real model acceptance.`

If replacing an older Part 2 pack before starting, replace only its Part 2 files. If progress already exists, merge the updated policy and templates without losing approved plan, results, API budget ledger or user decisions. Do not overwrite Part 1 files.
