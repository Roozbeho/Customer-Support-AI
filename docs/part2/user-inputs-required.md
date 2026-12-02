# Part 2 user inputs and pending decisions

**FINAL SYNTHETIC VERIFICATION PASSED · OPERATIONAL DECISIONS REMAIN**

| Input or decision | Status and when needed |
|---|---|
| Implementation start | User authorized implementation. Stage 1 preflight has run. |
| Model cache capacity · cleared | Stage 1 measured 33.21 GB available at the existing Hugging Face cache on November 28, 2026, above the 16 GB allowance. |
| Manual acquisition · cleared | User confirmed both downloads. Pinned sizes and digests passed offline verification. Installed torch/CUDA passed preflight. See the [checkpoint](08-progress-and-handoff.md#mandatory-manual-download-checkpoint). |
| Spoken synthetic Persian fixture · supplied and verified | User supplied `/home/roozbeh/Downloads/shipping_support_v2.wav` and the expected Persian spoken text. The clip is 14.97 seconds. Taraneh detected the unresolved delivery and misheard the follow-up phrase. The separate finance request uses synthetic text. |
| GapGPT live replay · cleared | The user authorized a third attempt for the same pinned synthetic clip. The reviewed transport and workflow passed extraction, summary and end-to-end verification. The user subsequently authorized 20 additional isolated synthetic requests, for a cumulative limit of 23. See the [attempt ledger](08-progress-and-handoff.md#live-api-budget-ledger). |
| Real transcript export authorization · operational only | Pending organizational approval. Confirm allowed data, minimization, redaction, evidence mapping and data handling before enabling external processing of actual customer calls. Synthetic verification can proceed independently. |
| Automatic routing calibration · operational only | Pending business policy and model calibration. Part 2 defaults real decisions to review. Retain existing ticket and review semantics and record any later approved routing policy. |

If the host GPU becomes occupied, the runtime or disk changes, or the exact GapGPT model is inaccessible, record the affected gate and request the smallest user action that resolves it. Any further increase to the API budget requires explicit approval.

See the [implementation plan](implementation-plan.md), [decisions](architecture-decisions.md), [repository map](repository-map.md) and [checkpoint and evidence ledger](08-progress-and-handoff.md).

The [final verification report](final-verification-report.md) records hardware fit, the preserved GapGPT evidence and the remaining checks.
