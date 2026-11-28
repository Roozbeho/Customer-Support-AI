# Customer Support AI — Part 2 instruction pack

This pack contains English Codex instructions, not implemented software. Extract into the **existing Part 1 repository root**, not a new project. It uses separate `docs/part2/`, `prompts/part2/`, `PART2-README.md` and `AGENTS-PART2-ADDENDUM.md` paths so that the existing Part 1 README, AGENTS.md and documentation are preserved. If these Part 2 paths already exist, review/merge rather than blindly overwrite. Commit or otherwise snapshot Part 1 before new implementation; preserve unrelated user work. Do not include secrets in Git.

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

## API secret setup

Rotate the previously shared API key. Use your existing ignored local secret file or approved secret manager. On Linux/bash, a session-only option without echoing or putting key in shell history is:

```bash
read -r -s -p 'GapGPT API key: ' GAPGPT_API_KEY; printf '\n'
export GAPGPT_API_KEY
export GAPGPT_BASE_URL=https://api.gapgpt.ir/v1
export GAPGPT_MODEL=qwen3.6-35b-a3b
```

The worker/model service must actually inherit this environment (an existing VS Code/Codex process may not inherit a variable set in another terminal; Compose containers need explicit secret/env mapping). Prefer the project's approved ignored secret mechanism for services. Never print the key, commit it, place it in prompts or pass it as a CLI argument. No live API test has been performed by preparing this pack. Actual model availability is tested by Codex in the user environment within budget.

## File guide

`docs/part2/01-specification.md`: scope and fixed decisions; `02-runtime-and-download-policy.md`: mandatory pause/6 GiB GPU; `03-taraneh-asr.md`: GPU-first ladder and tests; `04-mizan-int4.md`: exact user loading approach, real INT4 CUDA and decisions; `05-gapgpt-llm.md`: official API integration and minimal tests; `06-pipeline-integration.md`: existing durable pipeline and original evidence; `07-implementation-and-test-plan.md`: milestones/gates; `08-progress-and-handoff.md`: checkpoint and actual verification template. `09-execution-efficiency-policy.md`: mandatory manual downloads, scoped inspection, evidence reuse and full final regression. Six task prompts in `prompts/part2/` correspond to the workflow above. The addendum is merged after planning approval rather than overwriting AGENTS.md.

## Documentation references

- GapGPT quickstart: https://gapgpt.ir/platform-v2/docs/quickstart — OpenAI-compatible endpoint and chat completion example verified on 2026-11-28. Exact Qwen model ID provided by user; real access not verified.
- Mizan: https://huggingface.co/Nimruz/Mizan-v3-3B — official typed decision API and release loader; 4-bit kwargs must be confirmed against pinned release. Plain Transformers score calibration limitation documented.
- Taraneh: https://github.com/areffarhadi/persian-asr — author repository confirms Whisper-large-v3 derivative and HF identity. Direct model-card access unavailable during preparation, inspect pinned card/config during planning. https://huggingface.co/areffarhadi/Taraneh-WLarge
- PyTorch installation: https://pytorch.org/get-started/locally/ — select actual compatible wheel only after environment inspection.

No actual repository, GPU or paid account was available to verify during preparation; Codex must run the mandatory checks on the user machine. The download cap and paid API budget are intentional user constraints. No absolute bug-free guarantee.

## Resuming an interrupted session (not necessarily a download)
Send: `Read AGENTS.md, the Part 2 addendum, docs/part2/09-execution-efficiency-policy.md, the approved Part 2 plan and docs/part2/08-progress-and-handoff.md. Inspect current changes and verify the last checkpoint. Resume the next unverified milestone with focused reads and tests; do not repeat completed work without evidence of invalidation. Preserve mandatory final regression and real model acceptance.`

If replacing an older Part 2 pack before starting, replace only its Part 2 files. If progress already exists, merge the updated policy and templates without losing approved plan, results, API budget ledger or user decisions. Do not overwrite Part 1 files.
