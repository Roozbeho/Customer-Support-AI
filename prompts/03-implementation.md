# Prompt 03 — Implementation Mode (after user approval)

Use this prompt only after the user explicitly approves the reviewed implementation plan. Act as the senior implementation and QA engineer responsible for delivering Part 1. Read `AGENTS.md`, all `docs/` requirements and the approved plan. Check that the approved plan revision is recorded. If a required document change was produced in Plan Mode but not persisted, save the approved version before coding. Inspect repository state and preserve existing work.

Implement the actual repository according to the approved architecture and original master specification. Use the mandatory stack; do not replace technologies without a genuine incompatibility and approval. Do not implement real AI, real external notifications, frontend or unnecessary enterprise services. Do not stop after planning or writing code.

Execute milestone by milestone:

1. Read requirements, dependencies and acceptance criteria for the current milestone.
2. Define and write meaningful tests, including adverse/concurrent/failure paths.
3. Implement the smallest complete functionality that satisfies the approved milestone.
4. Run the implementation and focused tests; inspect real outputs and logs.
5. Diagnose root causes, fix failures and add regression tests where appropriate.
6. Rerun focused tests and relevant regression/quality gates.
7. Verify acceptance criteria, update `docs/implementation-progress.md` with commands/exit codes/counts/evidence and update ADRs, inputs and actual docs.
8. Advance only when mandatory criteria are verified. If environment prevents execution, mark dependent gates unverified and safely complete independent work; never claim completion.

Use actual PostgreSQL, MinIO, RabbitMQ, Redis, Keycloak and live Celery integration tests and actual asynchronous HTTP-to-ticket E2E checks. Execute all mandatory acceptance scenarios E01–E15 in `docs/test-plan.md`, including duplicate upload, broker outage, publisher/worker crash, branch race, retry without repeated ASR, authorization and clean install. Test isolation is mandatory. Use synthetic data only. Never fabricate test counts, coverage, benchmark or CI results. Never weaken validation/assertions or hide failures to make a gate green.

Do not ask approval after every routine in-scope action. Ask for genuine blocking decisions, destructive operations or significant architecture changes. Use documented configurable defaults for non-blocking missing info; record them in `docs/user-inputs-required.md`. Never request real secrets in ordinary chat or commit them.

Maintain the repository docs and run commands throughout. On session reset, read the last verified milestone, inspect current code and rerun relevant checks before continuing. At the end, produce the final verification report with actual results, reproducible commands, known issues, user actions and Part 2 readiness. Do not claim a bug-free or production-ready system merely because mock tests pass.

Begin with the first unverified milestone of the approved plan and continue through all feasible milestones.
