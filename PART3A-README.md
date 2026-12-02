# Customer Support AI — Part 3A: Frontend & User Experience

English coding-agent instruction pack. Part 1 (backend/infra) and Part 2 (real AI providers) are assumed completed and accepted by the user. Verify that assumption against local Git and recorded verification. This pack is a specification, not application code. It does not assert that any proposed endpoint or role already exists.

## Install the pack

Extract the archive into the existing repository root, not into a nested directory. Preserve the existing `AGENTS.md`, README, Part 1/2 plans, logs and evidence. The addendum is separate; merge its rules into the root AGENTS.md only after approval, without dropping prior rules. Never overwrite an existing progress file or plan containing work; merge it. Work on a dedicated branch from the verified Part 2 baseline (for example `feature/part3a-frontend`). Do not push. Check the baseline/tag, clean working tree or explicitly account for existing user changes; never reset them.

## Sequence (each role reads its named prompt)

| Order | Prompt | Suggested mode / effort |
|---|---|---|
| 1 | `prompts/part3a/01-planning.md` | Plan / High |
| 2 | `prompts/part3a/02-save-planning-docs.md` | Agent / Light, only if not saved in Plan mode |
| 3 | `prompts/part3a/03-independent-plan-review.md` | New session, Plan / High |
| 4 | `prompts/part3a/04-approve-save-commit-plan.md` | Agent / Light or Medium, only after user approval |
| 5 | `prompts/part3a/05-implementation.md` | New session, Agent / Medium |
| 6 | `prompts/part3a/06-resume-after-checkpoint.md` | Same session or new session if necessary, Agent / Medium |
| 7 | `prompts/part3a/07-independent-code-review.md` | New session, Agent / High |
| 8 | `prompts/part3a/08-fixes-final-verification.md` | Implementer, Agent / Medium |
| 9 | `prompts/part3a/09-final-commit.md` | Agent / Light, after acceptance |

Use the available capable coding model (e.g. Sol 6.2 if available) and effort settings. Effort names may vary. Each prompt is self-contained with references. You can simply instruct Codex to read and follow the selected file. Do not send all prompts at once. In Plan mode, if writing is unavailable, use prompt 02 to persist the actual plan and prompt 04 to persist reviewed changes. If an independent session uses a separate worktree, ensure it sees the same candidate commit or explicitly shared patch; never assume uncommitted changes exist in another worktree. Read-only review can use the current working tree in the same repository.

## Non-negotiable download checkpoint

Any **new file or combined acquisition/install exceeding 200 MB (200,000,000 bytes)**, or likely to exceed it with unknown transfer size, requires a manual user checkpoint BEFORE any prohibited transfer. This covers npm transitive packages, browser binaries, fonts, containers, OS packages and test assets. All Torch/CUDA stack and model-weight downloads are user-run regardless of size. Batch known missing assets, provide exact reproducible commands, pinned versions, cache paths, expected bytes, checks and disk requirements; persist progress and stop. User executes commands and confirms; then follow prompt 06 and verify local assets. No automatic download workaround. Reuse compatible installed assets.

## Scope and outputs

Build a Persian RTL, responsive desktop-first React/TypeScript application using the existing FastAPI, Keycloak, and database/worker contracts. Use Ant Design components and a custom coherent design, not an entire dashboard template. Complete only essential supporting API changes, with authorization and regression tests. No real CRM/call-center integration, SLA engine, notification delivery system, production cluster, or new AI model training in this phase. Basic business overview/analytics and role-specific workflows are included. Optional UI conveniences must not delay core functionality.

Required reading: `AGENTS-PART3A-ADDENDUM.md`, `docs/part3a/01-scope-and-acceptance.md` through `08-progress-and-handoff.md`. Existing plans and actual code are authoritative for implemented behavior; do not blindly copy illustrative endpoint names, roles or statuses. Review contradictions and record approved decisions. No automatic paid GapGPT calls. A real paid check that becomes genuinely necessary requires fresh authorization; Part 2 budget is not renewed.

Generated planning files (NOT supplied as fake completed plans): `docs/part3a/implementation-plan.md`, `architecture-decisions.md`, `repository-map.md`, `api-contract-map.md`, `ui-design-plan.md`, `user-inputs-required.md`, `architecture-review.md`. Generated after implementation: `code-review.md`, `final-verification-report.md`. Keep `08-progress-and-handoff.md` current. All paths relative to repository root.
