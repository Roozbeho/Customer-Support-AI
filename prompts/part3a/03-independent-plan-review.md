# Prompt 03 — Independent architecture and UX plan review (new session, High)

Act independently as senior frontend/backend architect, security and accessibility reviewer and QA lead. Do not start implementation. Read AGENTS.md, AGENTS-PART3A-ADDENDUM.md, all initial docs/part3a specs, saved implementation-plan.md, architecture-decisions.md, repository-map.md, api-contract-map.md, ui-design-plan.md, user-inputs-required.md and progress. Use the map to scope inspection but independently verify important assumptions against actual code and API tests. Check same baseline/worktree and note drift. Do not trust proposed endpoints as implemented.

Review:
- Existing Part 1/2 boundaries, minimal API changes, backward compatibility, migrations, scope and reuse; no duplicate backend or new business engines.
- Dependency choices, lockfile, bundle/runtime strategy, custom Persian RTL design, responsive layout, accessibility, actual component states, visual verification and maintainability.
- Keycloak flow, PKCE or existing BFF, session renewal, cache invalidation/logout, 401/403, role/department/object access, token/PII protection, direct URL and nested resource authorization.
- Real call upload, duplicate-safe behavior, media authorization/range/seek, actual timestamps/evidence version, multi/zero complaint states, no fabricated diarization, raw Mizan score labeling, original vs corrected results.
- Review concurrency, audit, duplicate ticket prevention, allowed ticket transitions/assignment, department isolation, admin constraints, metrics semantics and filter/pagination performance.
- Actual local deployment, real auth/infrastructure browser tests, negative paths, visual and keyboard checks, final complete regression and coverage, unchanged real AI evidence, no unauthorized paid API.
- Manual download rule: 200 MB per file OR combined acquisition, unknown likely-large, all Torch/CUDA/weights manual, npm/browser/image implicit downloads and exact checkpoint/resume procedures.
- Execution efficiency: no repeated whole-repo scans or model loads, reuse tests, meaningful focused checks, full final regression, independent quality review.

For each finding document ID, severity, source/plan reference, evidence, technical impact, proposed correction and required tests. Distinguish confirmed issue, assumption and risk. Correct plan where justified, preserve original valid decisions, flag blockers or scope changes needing user approval. Save complete `docs/part3a/architecture-review.md`, update affected planning files and progress; if Plan mode cannot write, provide precise complete changes for prompt 04 to persist. No app implementation, installs, prohibited transfers, paid API, commit or push. Mark REVIEWED — PENDING USER APPROVAL, or BLOCKED if critical issue unresolved. Report concise findings and wait for approval.
