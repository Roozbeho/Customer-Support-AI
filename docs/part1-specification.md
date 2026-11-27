# Part 1 — Core Backend & Infrastructure: master specification

**Status:** User-provided requirements; implementation not yet verified. This is the canonical scope document, supplemented by the architecture, decisions, implementation plan, test plan and integration guide in this directory.

## 1. Role and objective

Act as a senior software architect, Python backend engineer, database/distributed systems engineer, DevOps engineer, security engineer and QA engineer. After plan approval, implement a complete, executable repository, not merely a design or code snippets. Inspect files, install dependencies when permitted, run services and migrations, execute tests, inspect logs, fix bugs and document actual results. A feature is complete only when its acceptance criteria have been verified. Never claim a bug-free system or successful unexecuted tests.

## 2. Business problem

Customers call a company support center to report issues, requests and dissatisfaction. Calls are recorded, primarily in Persian. The company needs a system that receives recordings, securely stores them, transcribes them, identifies actual problems, documents relevant evidence and routes each problem to the responsible department. There may be zero, one or several distinct complaints in one call; one complaint may need primary and supporting departments. Some issues are resolved, ambiguous or sensitive. The company has approximately ten departments, but their number, names and responsibilities must be configurable, not hard-coded. Persian Unicode must work throughout storage, APIs, search-ready text and future RTL UI.

### Complete system vision (three parts)

1. **Part 1 (current):** Core backend, database, storage, broker, workers, reliable state management, auth, mock AI contracts/pipeline, ticket/review foundation and automated verification.
2. **Part 2 (future):** FFmpeg audio preprocessing, VAD, diarization/role identification, Taraneh-WLarge ASR, Persian transcript processing, Mizan-v3-3B decisions, independent LLM evidence extraction and summarization, alignment, validation, model serving and evaluation.
3. **Part 3 (future):** React/TypeScript/RTL dashboards, audio/evidence playback, real call center/CRM integration, notifications, advanced observability, load testing, production hardening, HA/DR and scaling (Kubernetes/KEDA only if justified).

Do not prematurely implement Parts 2 or 3. Part 1 must require no GPU, real AI credentials or genuine customer data. Mock outputs must be conspicuously synthetic and never delivered externally. Production configuration must reject accidental mock use. Create compatible interfaces and persisted contracts for later phases.

## 3. Required stack

| Layer | Required choice |
|---|---|
| Architecture | Modular monolith + independent asynchronous workers |
| API | Python, FastAPI, REST, OpenAPI |
| Validation/configuration | Pydantic v2, Pydantic Settings |
| Database | PostgreSQL, SQLAlchemy 2.x, Psycopg 3, Alembic |
| Object storage | MinIO/S3-compatible, boto3 |
| Messaging/tasks | RabbitMQ + Celery |
| Cache | Redis (not authoritative) |
| Identity | Keycloak, OIDC/JWT; application RBAC |
| Proxy/deployment | Nginx, Docker, Docker Compose |
| Internal HTTP | HTTPX |
| Logs/metrics | structlog or structured standard logging, prometheus-client |
| Tooling | uv + lockfile, Makefile, Ruff, mypy |
| Test tooling | pytest, pytest-asyncio, HTTPX, Testcontainers or isolated Compose |
| CI | GitHub Actions or existing equivalent |

Select and pin compatible stable Python, package and container versions after inspection. No floating image tags. Validate licensing/distribution suitability and compatibility of selected images; if an actual incompatibility exists, propose an alternative and obtain approval before a significant substitution. Avoid Kafka, Temporal, Kubernetes, Elasticsearch, vector databases and a full microservice architecture in this phase.

## 4. Required technical scope

The following requirements are detailed further in `architecture.md`, `test-plan.md` and `part2-integration-guide.md`. All mandatory requirements are stage-gated. Architecture decisions remain subject to review before coding.

### 4.1 Project bootstrap and configuration

Inspect existing repository, dependencies, tests, tools, permissions, ports and configuration (without exposing secrets). Preserve existing work. Provide clean package boundaries, reproducible uv lockfile, `.env.example`, development/testing/production settings, startup validation and safe test isolation. Validate required values, URLs, limits and environment names. Reject unsafe production settings, default secrets and mock-mode production. Never log secrets. Provide exact setup, migration and run instructions. See architecture for configuration and Compose services.

### 4.2 Infrastructure

Provide Dockerfiles and Compose definitions for Nginx, backend, PostgreSQL, Redis, RabbitMQ, MinIO, idempotent bucket init, Keycloak, audio/text/routing workers, outbox publisher and a migration job; add singleton maintenance/reconciliation scheduling where needed. Pin images; use persistent volumes, internal networks, restricted ports, readiness checks, graceful shutdown, process-safe connections, non-root containers where feasible and deterministic bootstrapping. Do not expose internal administration endpoints in production. Single-node development is not HA. Verify a clean install and restart persistence. Use test-only resources for destructive resilience exercises.

### 4.3 Data layer

Implement relational models and migrations for customers, calls, audio files, versioned transcripts/segments, complaints/evidence, departments/routing policy snapshots, assignments, tickets/history, jobs/stages/artifacts, model predictions, human reviews, users/roles/department memberships, audit logs, outbox/processed events, notifications and API idempotency records. Use UUIDs for exposed entities, UTC, FKs, unique/check constraints, indexes, safe concurrency, transactions and JSONB only where appropriate. No audio binaries in PostgreSQL. Version results and preserve original model decisions. Do not treat SQLite as a substitute for PostgreSQL integration testing. Use Alembic (not create_all) for operational schema changes and test supported upgrade/downgrade paths in isolated databases. Explicitly document irreversible migrations.

### 4.4 Department/customer management

Implement customer CRUD (no unsafe ordinary deletion) and configurable departments with unique codes, Persian names/descriptions, responsibility definitions, routing instructions, active flag and timestamps. Seed ten illustrative departments idempotently; definitions are not real company policy. Support versioned routing rules and historical references; deactivate rather than delete referenced departments. Distinguish `other`, `insufficient_information` and `no_complaint` from real departments. Reject routing to inactive departments. Actual production taxonomy is a user input.

### 4.5 Audio ingestion and storage

Support validated multipart audio upload, initially WAV, MP3, OGG, FLAC and M4A only when genuinely supported and tested. Validate actual content, bounded audio probe, MIME/extension policy, corruption, non-empty files, maximum bytes and duration. Use a bounded temp file or streaming; enforce limits at proxy and application; protect probe subprocesses (arguments not shell, timeout, resource limits). Do not perform real AI audio processing. Generate safe object keys, calculate SHA-256, persist original filename as metadata, format, size, duration, rate, channels, bucket/key, status and time. Separate checksum integrity from business deduplication. Use private buckets and authorized short-lived signed URLs or protected streaming; verify reachable client URLs and resource permissions. Track upload lifecycle, orphan/missing-object reconciliation and cleanup with grace periods. PostgreSQL and MinIO cannot commit atomically; do not pretend they can. Return HTTP 202 only after durable audio registration and committed job/outbox event. Broker downtime alone must not silently lose accepted work.

### 4.6 REST API

Implement the endpoint inventory in `architecture.md` under `/api/v1` plus liveness/readiness/dependencies/metrics. Validate request/response schemas; consistent error envelope, HTTP status codes, pagination/filter/sort with caps, request/correlation IDs, rate limiting and scoped idempotency. Limit detailed health/metrics to internal or authorized access. API must not wait for mock or real inference. Preserve a stable OpenAPI contract for future UI. Test all endpoints with successful and adverse paths.

### 4.7 Identity and authorization

Use Keycloak for authentication and validate JWT access tokens (signature, allowed algorithm, issuer, audience, expiry, suitable token type and key rotation/JWKS caching). Map stable issuer + subject to application users. PostgreSQL owns application roles and department scope; document role mapping and provisioning/revocation; avoid conflicting authorization sources. Enforce RBAC AND resource-level checks on every protected operation, including lists, evidence and signed URLs. Department assignment to one complaint does not grant access to an entire call containing other departments' data. Seed only development realm/users; never rely on a custom password system or default production credentials. Test with real Keycloak and controlled test keys.

### 4.8 Asynchronous processing and reliability

Use PostgreSQL-backed job/stage state machines, atomic claims, attempt counters, leases/heartbeats, execution fencing tokens, durable inputs/outputs, retryable and terminal states. Resume from last successful stage; distinguish retry from new versioned reprocessing. Persist branch completion, use a transaction-safe join and schedule each downstream transition reliably. Implement a transactional outbox for registration AND all critical stage transitions. RabbitMQ exchanges/queues/routing keys are explicit, durable and JSON-only; messages contain references/metadata, not raw audio or unrestricted text. Configure confirms, unroutable detection, acknowledgements, bounded concurrency/prefetch/timeouts, retry and DLQ/quarantine. Use real Celery worker processes, not just eager mode. Persist errors, classify transient vs permanent failures, use exponential backoff + jitter, bound retries, reconcile stale claims and support authorized manual retry. Consumer deduplication and database constraints must guarantee no duplicate business effects even with redelivery or publisher crash. Do not claim exactly-once delivery. See architecture for topology, state and invariants.

### 4.9 Mock AI pipeline

Implement typed provider interfaces and deterministic mock ASR, decision, extraction and summarization providers. Store synthetic flags and model/prompt/policy/pipeline versions. The original transcript is the common input to two independent branches: Mizan-style classification and LLM-style extraction/summarization. Classifier never consumes generated summaries as its primary input. Summarizer may depend on extracted complaints but not vice versa; preserve original evidence references. Aggregation waits for required artifacts regardless of arrival order, handles retries and failures, and runs effectively once. Use deterministic mock alignment for multi-complaint cases, not real semantic alignment. Invalid evidence/unknown departments/low confidence/disagreements must be handled by validation or review. Provide no-complaint, single, multi-complaint, multi-department, resolved, low-confidence, unknown, invalid, failure, timeout and duplicate scenarios. See integration guide for exact contracts.

### 4.10 Tickets and human review

Implement configurable mock routing, complaint and evidence persistence, primary/supporting department assignments, unique ticket numbers and duplicate prevention. Support ticket lifecycle and authorized assignment/reassignment, historical transitions, human review approval/correction/rejection, model history preservation and traceability to source call. Do not create tickets for no-complaint cases. Unknown/insufficient information must not auto-route. Confidence thresholds are explicitly uncalibrated development examples; real thresholds and resolved-case policies require user decisions. Do not send external notifications in Part 1; persisted mock notification records may represent intent only.

### 4.11 Redis, security, observability

Redis may cache safe short-lived data, rate limits and noncritical coordination. Use TTL and invalidation; critical correctness survives cache failure. Explicitly document fail-open/fail-closed behavior for security-sensitive rate limits. Add structured logs and correlation propagation, append-only application audit events, bounded metric labels, basic Prometheus metrics, readiness/liveness checks. No secrets or customer transcripts in logs by default. Apply least privilege, private storage, restricted CORS, safe serialization, proxy headers, size limits, authorization, security headers, secret handling and secure errors. Document TLS, backup and retention requirements for production; never invent legal retention periods or delete customer data without authorized policy. Full dashboards/tracing/HA are future scope.

### 4.12 Tests, automation, docs

Write meaningful tests before or alongside each component; execute and fix before passing the gate. Mandatory test coverage and acceptance scenarios are in `test-plan.md`. Implement actual Makefile targets and CI, not placeholders. Pin dependencies and verify clean build/start/migrations. Record exact commands, counts, failures, skips, coverage and evidence. Target 85% meaningful application line coverage and 90% for critical state/reliability/auth/routing code; measure branch coverage where possible and explain gaps. Never weaken tests to reach targets. Mock latency is not real model throughput.

## 5. Required delivery documentation

Maintain and expand the supplied documents. Create README and the following implementation-specific documents as the work proceeds (do not imply they already exist):

- `docs/database-schema.md`, `docs/api-reference.md`, `docs/authentication.md`, `docs/authorization.md`, `docs/object-storage.md`, `docs/message-broker.md`, `docs/processing-pipeline.md`, `docs/reliability.md`, `docs/mock-ai-providers.md`, `docs/testing.md`, `docs/deployment.md`, `docs/troubleshooting.md`, `docs/security.md`.
- Update `architecture.md`, `architecture-decisions.md`, `implementation-plan.md`, `implementation-progress.md`, `test-plan.md`, `user-inputs-required.md`, `part2-integration-guide.md`, `final-verification-report.md` to match the actual repository.
- Include Mermaid diagrams for overall architecture, ERD, registration/upload/outbox, processing and ticket state machines, parallel branch coordination, authentication and crash recovery.
- README must document prerequisites, startup, config, auth, migrations, seed, API/upload examples, mock scenarios, testing, troubleshooting and limitations. A new developer must be able to run it without undocumented steps.

Required Makefile targets: `setup build up down restart logs migrate seed health test test-unit test-integration test-api test-contract test-security test-resilience test-e2e lint format format-check typecheck coverage smoke-test verify`. Clearly protect explicitly destructive commands. CI must fail on mandatory check failures, run lint/format/typecheck/tests/coverage and Docker build/E2E where supported. Never claim remote CI ran if it did not.

## 6. Missing information and decisions

For non-blocking unknowns use documented configurable development defaults and continue. For genuinely blocking questions, state what is needed, why, affected components, options and recommended choice. Continue independent work. Never ask for secrets in chat or commit them. Record user questions in `user-inputs-required.md`. Do not ask for information already supplied or discoverable in repository. Do not invent operational capacity, legal rules, policy or credentials.

## 7. Definition of done

All mandatory gates in the plan and test plan pass with measured evidence: locked dependencies, clean Compose build/start, actual PostgreSQL migration, MinIO upload/access, RabbitMQ delivery, Redis cache, Keycloak auth, Nginx API, live Celery and outbox; secure role/resource checks; durable 202 registration; idempotent retry/DLQ/crash recovery; parallel mock pipeline; zero/one/many complaints and reviews/tickets without duplication; historical provenance; logs/metrics; test/lint/typecheck/coverage; clean install and documented handoff to Part 2. No real AI or real external notifications. Report unresolved issues and unverified gates explicitly; do not mark complete while mandatory verification remains blocked or failing.

## 8. Final deliverables

Complete implementation repository, exact startup and test commands, architecture and deviation summary, actual test and infrastructure verification report, known limitations/risks, required user actions, and Part 2 integration guide. The final answer must distinguish implemented, statically checked, unit-tested, integration-tested, E2E-tested and unverified behavior. Follow `AGENTS.md` and the approved milestone plan. Begin only the mode authorized by the user.
