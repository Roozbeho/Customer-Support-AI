# Part 2 milestone plan — focused verification

**DRAFT, pending planner inspection and approval.** Do not redo Part 1. Expand each milestone with actual files, commands, dependencies, risk, tests and acceptance criteria. Minimize token/time cost: focused tests for changed paths, one short real smoke per model mode where necessary, minimal live API calls; reuse fixtures and existing test suites. Do not write huge benchmark datasets or repeat whole Part 1 test matrix at every step. Run a targeted Part 1 baseline before changes. Run focused impact-based checks during development and the complete applicable Part 1 + Part 2 offline/non-paid regression suite and global quality gates at final acceptance. Coordinate review and fixes before this full run where possible. Real GPU/API checks are separate mandatory gates. Follow `09-execution-efficiency-policy.md`.

| Stage | Work | Required gate |
|---|---|---|
| 0 | Inspect repository, approved Part 1 docs, providers/state, environment, existing tests, GPU, cache and downloads | Actual baseline and risks; approved plan; download estimate; no application edits in Plan Mode |
| 1 | Dependency/runtime preflight, local model configuration, download checkpoints, GPU ownership design, mock compatibility | Verify actual CUDA ops/versions, asset paths and offline guards; pause for any new torch/CUDA or model weight downloads, and other acquisitions >1 GB or unknown likely-large; unit config/guard tests |
| 2 | Audio preprocessing, Taraneh provider, timestamp/normalization and precision ladder | Focused unit/contract tests; one real short Persian transcription, measured device/precision/VRAM; no diarization |
| 3 | Mizan INT4 adapter, native question/result schema, context bounds and GPU ownership | Focused tests and real NF4 CUDA load + 2–3 short SystemOne requests; inspect actual quantized layers/device, peak VRAM; sequential ASR→Mizan proof |
| 4 | GapGPT client, compact structured extraction/summary prompt, validated shared artifact, budget/privacy | Minimal mock HTTP test set; one real request now or defer to E2E; total live attempt budget <=2; no model substitution |
| 5 | Wire real providers, durable branches/join, evidence alignment, policy/routing/review, provenance | Targeted integration tests using existing fixtures, duplicate/error paths, original evidence classifier input, external privacy gate |
| 6 | End-to-end, review and final QA | One short actual synthetic upload through existing stack, within live API budget; independent review and fixes, full applicable offline regression suite, global lint/type/format/required coverage, actual report |

## Test policy
Write meaningful tests for each new module and critical behavior (positive, adverse, concurrency where relevant). Do not add test cases purely for coverage. Prefer parameterized unit tests and a few representative integration tests; no large performance or model accuracy evaluation in this phase. Do not repeatedly download/reload weights for unit tests. Mark GPU and live API tests explicitly opt-in; provide exact commands to run on user machine. Real tests must actually run when environment permits, not be left skipped by default and called passing. Do not force a complete 300-call evaluation; use short samples and report limitations. If test fixture speech unavailable, ask user for a short non-sensitive Persian recording. API budget and download gates override auto-retry/test commands. No genuine customer recordings sent externally. Run quality checks on modified code and relevant existing tests; do not silently weaken old tests.

## Acceptance matrix
| ID | Check | Evidence |
|---|---|---|
| A01 | Part 1 baseline preserved | actual targeted baseline and final complete applicable regression commands/outcomes |
| A02 | Heavy download guard | estimated assets, manual torch/weight and >1 GB checkpoints as applicable, user confirmation, local-only tests |
| A03 | No diarization | config, schema unknown speaker, no new diarization dependency |
| A04 | Real Taraneh | intelligible short Persian output, timestamps, actual mode and measured memory/time; fallback reasons |
| A05 | Real Mizan INT4 CUDA | verified quantized modules, GPU device, native typed output, 2–3 short requests, peak VRAM/time |
| A06 | Shared 6 GiB resource | sequential switch actually exercised; no overlapping residency; memory measurements |
| A07 | Actual GapGPT | exact URL/model, valid structured output/evidence, sanitized metadata, <=2 live attempts |
| A08 | Branch independence | classifier gets original text/evidence, not generated summary; one shared LLM call/artifact |
| A09 | Alignment/routing | multiple complaints, disagreement, no complaint, unknown/inactive department, human review, traceability |
| A10 | Reliable processing | retry preserves completed stages, duplicate-safe join/tickets, typed errors, no silent fallback |
| A11 | Security/privacy | no committed key, no real data in API smoke, external consent gate, sanitized logs |
| A12 | Real synthetic E2E | actual existing upload/storage/broker/workers/DB, real model outputs, correct final review/ticket state; if blocked mark unverified |
| A13 | Quality/handoff | measured focused and full final test counts, global lint/type/format/required coverage, limitations, run commands and Part 3 integration notes |

## Final acceptance
All mandatory real checks must be verified to claim full completion. Taraneh CPU is explicitly permitted only after documented GPU attempts/unsupported modes; Mizan CPU or unquantized fallback is NOT permitted. Do not claim Qwen exact-model access without actual request. API budget exhausted or download pending is a blocker, not a reason to invent results. Record actual commands/results in progress report. Independent reviewer should focus on high-risk changed code and avoid additional paid calls or GPU reloads unless essential and approved. Fix findings and run focused regressions, then execute the mandatory full offline regression gate on the final candidate; repeat only when required by material changes. No final acceptance if required tests are unverified. Defer large benchmark, calibration and load tests to later phases.

## Stage-gate scheduling
- Initial: repository/test map, targeted Part 1 baseline and exact test selection plan.
- Stages 1–5: focused changed-path and dependent tests; widen immediately for cross-cutting risk; log exact evidence, do not repeatedly run all Part 1 tests.
- Stage 6: real smoke/E2E evidence if not already valid, independent review, fixes, focused retests, then complete offline regression and global quality gates. Mandatory real local infrastructure suites are included. GPU and live API checks are separately opt-in but required; reuse valid evidence, never mark deselected tests as passed.
- Final candidate identity must match evidence; later material fixes require appropriate re-verification. Missing infrastructure or exhausted API budget is a blocker, not a pass.
