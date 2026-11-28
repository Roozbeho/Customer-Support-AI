# Part 2 progress, download checkpoints and final verification

**APPROVED — READY FOR IMPLEMENTATION**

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
| 1 Runtime/download | Not started | — |
| 2 Taraneh | Not started | — |
| 3 Mizan | Not started | — |
| 4 GapGPT | Not started | — |
| 5 Integration | Not started | — |
| 6 Final QA | Not started | — |

## Mandatory manual download checkpoint (repeat when needed)

Planned checkpoint after approval. The [acquisition batch](implementation-plan.md#manual-acquisition-batch) records the pinned commands, cache path and verification. Up to 12,577,196,894 bytes of model files remain. The November 28 filesystem recheck found 33,206,169,600 bytes available at the existing cache on `/home`, clearing the 16 GB allowance. Root, which holds `/tmp`, had 13,850,243,072 bytes available. Stage 1 rechecks capacity before handing off. Installed compatible torch/CUDA transfer is currently zero. The checkpoint has not started.

```text
Checkpoint ID / status: WAITING_FOR_USER_DOWNLOAD
Last completed milestone and tests:
Blocked operation and reason:
Required artifact(s), pinned version/revision, estimated missing transfer and disk requirement:
Actual environment / activation path:
Exact user shell commands (no placeholders except secrets handled separately):
Expected destination/cache and verification commands:
What to tell Codex after completion:
Next milestone / exact resume checks:
```
Stop implementation after writing checkpoint. No automatic download or polling. After user confirmation inspect local assets and offline load; record actual outcome. Batch known downloads when possible.

## Runtime measurements
| Check | Target / actual | Load seconds | Inference seconds | Peak allocated/reserved GiB | Other evidence / status |
|---|---|---|---|---|---|
| Taraneh CUDA FP16/BF16 | Pending | — | — | — | — |
| Taraneh CUDA quantized (only if needed) | Pending | — | — | — | — |
| Taraneh CPU (only if needed) | Pending | — | — | N/A | — |
| Mizan NF4 CUDA | Pending | — | — | — | actual quantized modules/device required |
| Sequential ASR→Mizan | Pending | — | — | — | exclusive GPU ownership evidence |
| GapGPT Qwen | Pending | N/A | — | N/A | exact model and validated output |

Record GPU total/free memory and process memory where possible, actual runtime/precision/revision and fallback reasons. Distinguish PyTorch allocator statistics from total VRAM. Use a short synthetic or non-sensitive utterance; no claimed WER/accuracy from tiny smoke tests.

## Live API budget ledger
Default total allowed attempted requests: 2 across all sessions. Reserve each attempt before sending; count failed/timeout attempts too; no automatic retry. Record attempt number, purpose, model, status, latency and usage if returned, sanitized error and whether reused in E2E. Do not record key, headers, reasoning trace or private transcript. Zero reservations and zero sends. The future locked host ledger is authoritative for enforcing the cap across sessions and treats uncertain reservations as spent.

## Final verification
For A01–A13 from test plan record actual command/evidence, expected vs observed result, passed/failed/skipped/unverified. Report actual unit/contract/integration counts, targeted baseline and complete final Part 1 + Part 2 offline regression results (including required infrastructure suites), real model checks, global lint/type/format/required coverage, real E2E status. List exact reproduction commands and actual config paths. Include user inputs: replacement API key via secure env, manual downloads if pending, audio fixture if needed, GPU/permissions, authorization for external transcript processing, routing policies and calibration. Record known limitations (no diarization, one GPU concurrency, model quality not validated at scale, external dependency, paid call idempotency limits). Document Part 3 handoff, real provider interfaces, operational configuration and remaining privacy/security requirements.

Final verdict: NOT VERIFIED. Part 2 acceptance gates remain pending.

## Repository map and next action

Use the [repository and test map](repository-map.md). The exact next milestone is **Stage 1 · Runtime preflight and manual acquisition checkpoint**, after a new implementation instruction. Read the approved plan and evidence, inspect Git and drift, recheck the host interpreter, CUDA, cache capacity, pinned asset manifests and other acquisition estimates. Batch the exact user-run commands in the checkpoint and pause for confirmation. Then verify local files and proceed with the Stage 1 runtime and transport gates. Apply the approved agent addendum during the authorized implementation phase. Resume by checking the relevant changes, environment and evidence, expanding scope when dependencies or safety checks require it.

## Verification evidence index (append concise rows)
| Gate/test ID | Exact command / exit / counts | Candidate identity + relevant input/config/runtime/asset revision | Evidence path | Valid / invalidated / blocked; reason |
|---|---|---|---|---|
| Focused Part 1 baseline | Plan command, exit 0, 64 passed, 0 skipped | Commit above, local Python 3.12.16 and uv 0.13.10 | Planning terminal result | Valid for baseline only |
| Independent review baseline | Command below, exit 0, 55 passed in 1.40 seconds, zero skips | Part 1 HEAD above, provider contracts/settings/OIDC | Independent architecture review | Baseline only |
| Host CUDA/NF4 preflight | Tiny tensor sum and NF4 double-quantization on CUDA passed | RTX 3060 Laptop GPU and installed wheel stack, see repository map | Planning terminal result | Preflight only |
| Final complete offline regression | Pending | Pending | — | Not run |

Record test impact and any valid reused inference evidence here, with justification and actual log path. Include the next unverified gate and scope of next file reads. Store full logs outside agent context if needed, do not copy large outputs or secrets into this file. On resumption consult the ledger and verify changed files/config/environment; no repeat downloads, full-repository scans, model reloads or tests merely due to session reset. Preserve earlier evidence and never overwrite this file with the initial template. Follow `09-execution-efficiency-policy.md`.

For any missing torch/CUDA or model-weight artifact, use the manual checkpoint regardless of size. Other acquisitions exceeding 1 GB total/individual or with unknown likely-large transfer also require a checkpoint. Never discard existing progress or reset paid attempts when updating this template.

### Independent review command

```bash
PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 UV_OFFLINE=1 \
  uv run --locked --no-sync pytest -q -p no:cacheprovider --require-no-skips \
  tests/contract/test_providers.py tests/unit/test_settings.py tests/security/test_oidc.py
```

Review observed 6,144 MiB total and 5,754 MiB free GPU memory and verified the cached Mizan loader SHA-256 recorded in the plan. No Part 2 implementation, real verification or acquisition began during review or documentation finalization.
