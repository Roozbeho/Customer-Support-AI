# Coding agent instructions — Customer Support AI, Part 1

Read this file first, then `docs/part1-specification.md`, `docs/architecture-review.md`, `docs/implementation-plan.md`, `docs/architecture.md`, `docs/architecture-decisions.md`, `docs/test-plan.md`, `docs/user-inputs-required.md`, `docs/part2-integration-guide.md`, and `docs/implementation-progress.md`. These documents jointly define the project. Preserve `docs/planning-output.md` as the historical proposal. The revised plan and all implementation gates still await explicit approval or verification, as applicable.

## Mission and boundaries

Build a working, tested backend for Persian customer-support call ingestion, durable storage, asynchronous processing and ticket routing with mock AI providers. Part 2 adds real Taraneh-WLarge, Mizan-v3-3B and generative LLMs; Part 3 adds the frontend, real CRM/telephony integration and production engineering. Do not download AI weights, require a GPU, implement a real frontend or send actual external notifications in Part 1.

Mandatory stack includes FastAPI, Python, Pydantic v2/Settings, PostgreSQL, SQLAlchemy 2.x, Psycopg 3, Alembic, S3-compatible storage with boto3, RabbitMQ, Celery, Redis (non-authoritative), Keycloak/OIDC, Nginx, Docker Compose, HTTPX, uv, pytest, Ruff, mypy, Makefile, structured logging, basic Prometheus metrics and CI. The user conditionally authorized SeaweedFS 4.55 in place of the original MinIO-specific requirement. Apply the full live storage gate in ADR 004. Use pinned compatible dependencies and images. Start with a modular monolith and separately scalable workers. No Kafka, Kubernetes, Temporal, vector database or unnecessary microservices in Part 1.

## Working modes

- **Planning:** inspect repository and environment read-only, identify conflicts and dependencies, propose milestones, test gates and decisions. Do not implement application code or start mutating services; present the plan for approval. Save or update planning documents only if permitted by the user/tool mode; otherwise supply the plan in the response.
- **Architecture review:** independently challenge the proposed design; update the plan after resolving findings, but do not implement until approval.
- **Implementation:** follow the approved plan; preserve existing work; execute tests at each milestone and fix failures. Do not request approval for ordinary in-scope changes. Ask before destructive actions, major architecture changes or operations requiring real credentials.
- **Independent code review:** inspect actual code and tests; reproduce issues; report evidence and severity; do not alter implementation unless asked.
- **Final verification:** rerun all required gates, report actual results and unresolved limitations; never fabricate success.

Use the task prompts under `prompts/` for the currently authorized mode. Application implementation requires explicit approval of the saved revised plan. Authorization to save review documentation is separate. Resolve conflicts in the decision records and preserve mandatory requirements. The original specification and later explicit user decisions govern implementation.

## Engineering rules

- PostgreSQL is authoritative. Redis, Celery result backends and in-memory state must not be the sole source of critical state.
- Persist original source audio, transcript/evidence provenance and versioned model/policy results. Never overwrite history during reprocessing or human correction.
- Classification and LLM extraction/summarization are independent branches over the immutable original transcript. Summarization can follow extraction. Keep summary prose out of classifier requests and routing decisions. Align complaints using original evidence and deterministic fixtures in mock mode.
- Use at-least-once messaging with idempotent effects, PostgreSQL-owned dispatch and retries, transactional outbox, fencing and duplicate-safe processing. Use a stable issue ID for ticket uniqueness across runs.
- Validate all external inputs, enforce resource-level authorization server-side, protect recordings and evidence, redact secrets and PII, and never send mock results to real systems.
- Use synthetic test data and isolated infrastructure. No real production credentials, customer recordings or destructive data reset commands without explicit authorization.
- Keep API endpoints free of heavy AI work. Return acceptance only after durable registration.
- Prefer simple, testable implementations; document material trade-offs and dependency compatibility.

## Required verification loop

For every milestone, read requirements, define acceptance criteria, write tests, implement, run the actual gates, fix failures, rerun focused and regression tests, and record evidence before proceeding. Run live PostgreSQL, SeaweedFS, RabbitMQ, Celery, Redis, Keycloak and Nginx integration tests. Mocks and eager mode are insufficient for those gates. Use bounded polling and compare durable state. Record failures and skip reasons. When the environment blocks a gate, continue independent work safely and leave the dependent gate unverified.

Update `docs/implementation-progress.md` after each stage, `docs/architecture-decisions.md` for meaningful decisions, `docs/user-inputs-required.md` for unresolved inputs, and `docs/final-verification-report.md` at final acceptance. Keep the approved plan current; any material change requires explicit review. Record file paths, commands, measured results, discovered issues and remaining risks.

## Context handoff

On resumption or context reset, read the above files, inspect `git status` and current code, check the last verified milestone, and rerun the relevant gate before continuing. Never assume a milestone was completed just because a file exists. Do not discard unrelated user changes.

## Part 2 phase-specific overrides

The Part 1 rules above are retained for their phase. Part 2 uses the approved plan in `docs/part2/implementation-plan.md` and the authorized prompt under `prompts/part2/`. The plan was independently reviewed and approved before implementation started. On resumption, use `docs/part2/08-progress-and-handoff.md`, the repository map and scoped reads under the mandatory `docs/part2/09-execution-efficiency-policy.md`. The Part 1 security, durability, idempotency, architecture and verification requirements still apply.

- Run Taraneh-WLarge locally on CUDA first. Before CPU fallback, exhaust the approved feasible lower-precision GPU options. Run Mizan-v3-3B on CUDA with actual bitsandbytes INT4 NF4 double quantization and the native SystemOne head. Serialize GPU execution and residency across models. Omit speaker diarization and role inference.
- Use GapGPT at `https://api.gapgpt.ir/v1` with `qwen3.6-35b-a3b`. Keep the key in the secure environment. Use synthetic data for live verification with at most two cumulative attempted requests by default and no automatic live retry. Actual call export requires company authorization and safeguards.
- All new PyTorch, CUDA stack and model weight downloads are user-run. Before any other acquisition, estimate all missing bytes, including implicit dependencies and container layers. Stop at a documented manual checkpoint for any individual or combined acquisition over 1 GB or of unknown likely-large size. Give pinned commands and paths, wait for confirmation, then verify assets and load locally. See `docs/part2/02-runtime-and-download-policy.md`.
- Independently classify and extract from the original transcript. Reuse one persisted, validated GapGPT response for extraction and summary. Align complaints to original evidence with Mizan as needed and send uncertain results to human review.
- Reuse the existing tests and fixtures. Run focused tests after each changed component, widen them for correctness, security and dependency impact, and run the full applicable offline and local infrastructure regression and global quality gates at final acceptance. Verify actual GPU inference, the shared GPU switch, GapGPT and a synthetic real end-to-end run separately. Reuse still-valid evidence and avoid unnecessary model reloads.
- Record actual evidence, blockers and the cumulative live API budget in the Part 2 handoff ledger. Ask for user involvement only for real blockers, significant changes or destructive actions. Keep private transcripts and credentials out of tests and logs.

## Part 3A phase-specific overrides

- Preserve existing AGENTS.md instructions and Part 1/2 architecture, security and acceptance. Follow this addendum and the Part 3A docs. For conflicts, stop and document material issues; the stricter download/authorization policy applies to Part 3A. Never invent prior results.
- Planning first, persist plan, independent review, explicit user approval, implementation, independent code review, corrections and complete final verification. Do not start app changes before approval. Do not push or discard user changes.
- Use existing code, migrations, auth, fixtures, mocks, worker harness and infrastructure. Initial scoped discovery once; subsequently inspect changed/relevant code and dependencies, widening for correctness/security. Save concise evidence and next milestone in progress. Do not repeatedly scan the repository or rerun expensive work.
- Build real working UI using existing backend APIs, not a disconnected mock dashboard. No fabricated metrics, permissions, predictions, timestamps, customer information, notifications or successful states. Synthetic fixtures must be clearly confined to tests/development. Unsupported features are explicit and deferred rather than fake enabled controls.
- Use Persian RTL UI, coherent custom Ant Design design, responsive layout, accessible controls, real loading/error/empty states, real server-side authorization. Frontend never directly accesses DB/broker/object store credentials/AI providers. Do not expose keys or tokens or log customer content. Do not assume roles or endpoint paths without inspecting actual contracts.
- Manual download gate: any new file or combined acquisition over 200,000,000 bytes, or unknown likely-large acquisition, must be user-run; all Torch/CUDA and model weights must be user-run regardless of size. Includes implicit npm/pnpm, browser downloads, Docker pulls, pip/uv and scripts. Before transfer, provide exact commands, versions, destination, estimated sizes and verification, persist checkpoint, stop. No splitting or silently resetting thresholds. Follow `docs/part3a/07-execution-and-download-policy.md`.
- Do not call paid GapGPT, download weights, or change AI models for frontend tests. Use actual backend with existing offline/mock providers and synthetic data for browser integration. Real Part 2 verification is reused only while relevant evidence is valid; if invalidated, flag and request authorization for minimal re-verification. No automatic paid retries.
- Focused tests after changes; broaden based on actual impact. Final complete applicable offline Part 1+2+3A regression, browser E2E, global quality gates and required coverage are mandatory. Never weaken assertions, hide skips, use mock success as real provider success, or falsely claim acceptance. Actual visual browser inspection at required viewports, not screenshots alone as functional proof. Report blockers.

The approved plan is `docs/part3a/implementation-plan.md`. Apply the accepted findings in `docs/part3a/architecture-review.md` and resume from `docs/part3a/08-progress-and-handoff.md`.

## Architecture Studio maintenance

- When a change affects system boundaries, database schemas or migrations, API contracts, business workflows, dependencies, security boundaries, or deployment, regenerate the repository-derived graph with `npm --prefix tools/architecture-studio run architecture:generate` and run `npm --prefix tools/architecture-studio run architecture:validate`. Review the affected explorer views and compare snapshots when a previous extraction is available.
- Keep source evidence and unresolved patterns current. Update the extractor and its focused tests if a new declaration pattern changes coverage. Preserve stable entity identifiers, local layouts, manual annotations, and proposed branches during regeneration.
- Keep the studio isolated from application runtime. Use offline code and configuration discovery, omit sensitive values, and follow the repository's download gates. Record verification results and any coverage gaps in the change handoff. See `tools/architecture-studio/README.md`.
