# Part 2 user inputs and pending decisions

**APPROVED — READY FOR IMPLEMENTATION**

| Input or decision | Status and when needed |
|---|---|
| Implementation start | Plan approved November 28, 2026. A separate user instruction is required to start Stage 1. |
| Model cache capacity · blocks acquisition | Review measured 10.70 GB free on home. Confirm at least 16 GB free at the existing cache or identify an alternative cache with sufficient space. Recalculate the remaining bytes if it changes. |
| Manual acquisition · blocks local model gates | Pending Stage 1 capacity check. User runs the pinned Taraneh and Mizan commands and confirms completion. Observed compatible torch/CUDA requires zero new bytes. Any additional torch/CUDA or weight download, or other >1 GB or unknown likely-large acquisition, requires a revised manual checkpoint. |
| Spoken synthetic Persian fixture · blocks real ASR/E2E | User chose to provide a local recording and expected text. Supply the local path and utterance before the real gate. Target 5–15 seconds, preferably clear unresolved delivery and billing complaints. Generated PCM remains suitable for offline media tests. |
| GapGPT key and test opt-in · blocks paid checks | Before the separate live gate, securely configure a replacement `GAPGPT_API_KEY` for the test text worker and explicitly enable the isolated synthetic run. Keep the key out of chat, docs, shell arguments and logs. Record the fixture digest. Access to the exact model remains unverified. |
| Real transcript export authorization · operational only | Pending organizational approval. Confirm allowed data, minimization, redaction, evidence mapping and data handling before enabling external processing of actual customer calls. Synthetic verification can proceed independently. |
| Automatic routing calibration · operational only | Pending business policy and model calibration. Part 2 defaults real decisions to review. Retain existing ticket and review semantics and record any later approved routing policy. |

If the host GPU becomes occupied, the runtime or disk changes, or the exact GapGPT model is inaccessible, record the affected gate and request the smallest user action that resolves it. Increasing the two-attempt API budget requires explicit approval.

See the [implementation plan](implementation-plan.md), [decisions](architecture-decisions.md), [repository map](repository-map.md) and [checkpoint and evidence ledger](08-progress-and-handoff.md).

Proxy dependency resolution, GPU fit and exact GapGPT access are technical verification items. Request user input only if a stage encounters a blocker. No current approval or architectural blocker prevents starting Stage 1 once instructed.
