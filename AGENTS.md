# Coding agent instructions — Customer Support AI, Part 1

Read this file first, then `docs/part1-specification.md`, `docs/architecture.md`, `docs/architecture-decisions.md`, `docs/implementation-plan.md`, `docs/test-plan.md`, `docs/user-inputs-required.md`, `docs/part2-integration-guide.md`, and `docs/implementation-progress.md`. These documents jointly define the project. Do not infer that a proposed design or template is already implemented or verified.

## Mission and boundaries

Build a working, tested backend for Persian customer-support call ingestion, durable storage, asynchronous processing and ticket routing with mock AI providers. Part 2 adds real Taraneh-WLarge, Mizan-v3-3B and generative LLMs; Part 3 adds the frontend, real CRM/telephony integration and production engineering. Do not download AI weights, require a GPU, implement a real frontend or send actual external notifications in Part 1.

Mandatory stack: FastAPI, Python, Pydantic v2/Settings, PostgreSQL, SQLAlchemy 2.x, Psycopg 3, Alembic, S3-compatible MinIO, boto3, RabbitMQ, Celery, Redis (non-authoritative), Keycloak/OIDC, Nginx, Docker Compose, HTTPX, uv, pytest, Ruff, mypy, Makefile, structured logging, basic Prometheus metrics and CI. Use pinned compatible dependencies and images. Start with a modular monolith and separately scalable workers. No Kafka, Kubernetes, Temporal, vector database or unnecessary microservices in Part 1.

## Working modes

- **Planning:** inspect repository and environment read-only, identify conflicts and dependencies, propose milestones, test gates and decisions. Do not implement application code or start mutating services; present the plan for approval. Save or update planning documents only if permitted by the user/tool mode; otherwise supply the plan in the response.
- **Architecture review:** independently challenge the proposed design; update the plan after resolving findings, but do not implement until approval.
- **Implementation:** follow the approved plan; preserve existing work; execute tests at each milestone and fix failures. Do not request approval for ordinary in-scope changes. Ask before destructive actions, major architecture changes or operations requiring real credentials.
- **Independent code review:** inspect actual code and tests; reproduce issues; report evidence and severity; do not alter implementation unless asked.
- **Final verification:** rerun all required gates, report actual results and unresolved limitations; never fabricate success.

Use the task prompts under `prompts/` for the currently authorized mode. If no plan is approved, do not silently begin application implementation. The supplied milestone plan and architecture are initial proposals until reviewed. Resolve any conflicts explicitly; do not silently weaken requirements. The approved specification and recorded decisions govern implementation, subject to later explicit user changes.

## Engineering rules

- PostgreSQL is authoritative. Redis, Celery result backends and in-memory state must not be the sole source of critical state.
- Persist original source audio, transcript/evidence provenance and versioned model/policy results. Never overwrite history during reprocessing or human correction.
- Classification and LLM extraction/summarization are independent branches over the original transcript. Never use generated summaries as the primary decision input. If needed, align complaints using original evidence; do not invent semantic alignment in mock mode.
- Use at-least-once messaging with idempotent business effects, transactional outbox, durable state and duplicate-safe processing. No claim of exactly-once delivery.
- Validate all external inputs, enforce resource-level authorization server-side, protect recordings and evidence, redact secrets and PII, and never send mock results to real systems.
- Use synthetic test data and isolated infrastructure. No real production credentials, customer recordings or destructive data reset commands without explicit authorization.
- Keep API endpoints free of heavy AI work. Return acceptance only after durable registration.
- Prefer simple, testable implementations; document material trade-offs and dependency compatibility.

## Required verification loop

For every milestone: read requirements → define acceptance criteria → write tests → implement → run actual tests → diagnose and fix → rerun failed and regression tests → record evidence → proceed. Run real PostgreSQL, MinIO, RabbitMQ, Celery and Keycloak integration tests; mocks/eager mode are not substitutes. Do not hide failures, weaken assertions or fake output. Use bounded polling instead of arbitrary sleeps for async tests. Record skipped tests and why. No mandatory gate may be marked passed without execution. If blocked by environment, continue independent work safely and label dependent gates unverified; do not declare completion.

Update `docs/implementation-progress.md` after each stage, `docs/architecture-decisions.md` for meaningful decisions, `docs/user-inputs-required.md` for unresolved inputs, and `docs/final-verification-report.md` at final acceptance. Keep the approved plan current; any material change requires explicit review. Record file paths, commands, measured results, discovered issues and remaining risks.

## Context handoff

On resumption or context reset, read the above files, inspect `git status` and current code, check the last verified milestone, and rerun the relevant gate before continuing. Never assume a milestone was completed just because a file exists. Do not discard unrelated user changes.
