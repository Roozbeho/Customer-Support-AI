# Part 1 test plan — mandatory verification requirements

**Status:** Initial test specification; no tests executed yet. Planner must map each test family and acceptance scenario to concrete files, fixtures, commands and stage gates. Implementation agent must execute and record actual results. Do not mark a gate passed on the strength of this document alone.

## 1. Test infrastructure and quality gates

Use pytest, pytest-asyncio, HTTPX, Testcontainers or isolated Docker Compose. Unit tests may mock providers; real integration tests must use actual PostgreSQL, RabbitMQ, Redis, MinIO, Keycloak and live Celery workers. SQLite does not substitute for PostgreSQL; Celery eager mode does not substitute for broker/worker tests. End-to-end tests begin with HTTP audio upload and real authorization and finish with durable async results. Use synthetic Persian text and audio only; no GPU or production data. Use independent DB, bucket, RabbitMQ vhost/queues, credentials and test network/project. Validate environment and guard destructive operations. Ensure tests are repeatable, order-independent, deterministic where appropriate, and clean up fixtures safely. Use bounded polling with deadlines instead of fixed sleeps for async state assertions. Fault injection must only target isolated test services. Test failure paths and durable state, not just return codes.

For every component: define expected outcomes, write tests, implement, execute focused tests, inspect failures, fix, rerun focused + regression tests, record evidence, then proceed. Mandatory failures block dependent milestones. Environmental blockers must be marked unverified; continue independent work only. No invented results, hidden failures, weak assertions or unjustified skips. Target >=85% meaningful application line coverage and >=90% for critical business/state/auth/routing/outbox/idempotency logic; measure branch coverage where feasible, document gaps. Never equate coverage with lack of bugs.

## 2. Detailed test matrix

Every item below is a required test case or test family where applicable. Combine parameterized tests when helpful; ensure traceability to requirements.

| Component / stage | Required verification |
|---|---|
| Settings (1) | Valid load, missing required values, invalid DB URL/numeric values/environment, env-specific behavior, unsafe production defaults/secrets, mock rejection in production, prevention of test-to-production connections, secret redaction |
| Project and API baseline (1) | Import, app startup/shutdown, dependency lifecycle, error envelope, request IDs, OpenAPI generation, lint/format/type checks |
| Infrastructure (2) | Pinned image build, container health, Postgres/Redis/RabbitMQ connectivity, MinIO bucket init and repeat, OIDC discovery, migrations, worker connectivity once available, API dependency readiness, restart persistence, clean installation, Nginx routing/limits, restricted internal ports |
| Database (3) | Empty DB migration, supported downgrade/upgrade, FK/unique/check constraints, required fields, invalid relationships, 1:N/N:M, transactions/rollback, concurrent updates, duplicate ticket/external call prevention, repository CRUD, pagination/filter, Persian Unicode, UTC, JSONB, transcript/model history, session cleanup |
| Authentication (4) | Valid JWT, missing/expired token, invalid signature/issuer/audience/algorithm/type, JWKS cache/rotation, real Keycloak login/token flow, user mapping, revocation/provisioning policy, unsafe token rejection |
| Authorization (4,11,12) | Every role/resource permission; least privilege, cross-department detail/list denial, complaint evidence and full audio restrictions, admin denial, privilege escalation, reviewer permissions, integration service without admin access, audit access |
| Customer/department/policy (5) | CRUD, missing/duplicate codes, Persian text, filtering, activation/deactivation, preserve historical references, routing inactive rejection, example seeds idempotent, non-department outcomes, policy snapshots/history, unauthorized modification |
| Audio and storage (6) | Valid WAV and each advertised format; empty/oversized/too long/unsupported/corrupt/spoofed MIME; malicious filename/path; safe key; SHA-256 and metadata; real MinIO retrieval; auth before signing; signed URL expiry/client accessibility; storage failures; DB failure after upload; abandoned/orphan/missing object recovery; active upload cleanup race; concurrent uploads and bounded memory/disk; no enqueue before durable object |
| API idempotency (6,7) | Same key+payload same result; different payload conflict; caller/operation scope; concurrent duplicates; external ID dedup; restart between requests; fingerprint includes audio/metadata; in-progress and expiry/recovery behavior |
| All REST endpoints (4–12) | Success, missing/invalid fields/UUID, not found, duplicate, unauthorized/forbidden, resource-level isolation, state errors, pagination/filter/sort/caps, DB/dependency failure, status codes, error envelope, response schemas, Persian text. Exercise every exposed mutation and relevant list/detail endpoints. |
| Job and stage state (7) | Valid and invalid transitions, retries/terminal state, cancellation semantics, concurrent claims, heartbeat/lease, stale recovery/fencing, stale execution token rejection, output persistence, resume last success, explicit reprocessing version/lineage |
| RabbitMQ (7) | Exchange/queue/binding, real publish/consume, routing/isolation, persistent configuration, confirms/unroutable detection, ack, invalid JSON/schema, actual Celery envelope compatibility, duplicate delivery, broker restart/reconnect, DLQ/quarantine, no audio binary or unsafe serialization |
| Outbox (7) | Atomic business+outbox commit/rollback, confirm before marking, broker unavailable, retry, crash before publish, crash after publish before mark, duplicates, concurrent publishers, stale claim recovery, consumer dedup with durable effects, eventual processing, no duplicate tickets, downstream transitions not lost |
| Celery workers (8) | Real worker start/task registration, queue-specific tasks, success, transient/permanent error, bounded retry+jitter, timeout, retry exhaustion, worker termination/restart and recovery, session process isolation, concurrency/prefetch, preserve earlier success, DLQ, graceful shutdown |
| Failure recovery (7,8) | Transient/permanent/validation/security/dependency/resource-exhausted/unknown failure policy; poison messages terminate; manual retry authorization; stale job reconciliation; duplicate DLQ replay harmless; retry owner prevents double scheduling; no sensitive error payload |
| AI contracts and mocks (9) | Typed schemas, required fields, finite scores/ranges, choice vs multi-label semantics, optional confidence, invalid departments, evidence cross-call/version rejection, deterministic scenarios, model version provenance, original transcript input, summary-independent classification, replaceable provider interfaces |
| Parallel pipeline (10) | Successful real async pipeline, both branch completion orders, summarization delay, each branch failure/retry, restart mid-branch, duplicate completion, concurrent join, exactly one effective aggregation, no premature join, optional-stage handling, no/multi-complaint, review/ticket and artifact persistence |
| Tickets/reviews (11) | Unique numbering, one/many tickets, dedup, primary/supporting assignments, inactive rejection, no/unknown complaint behavior, valid/invalid status transitions, human approve/correct/reject, low-confidence review, unauthorized access, reassignment/concurrent edits, original predictions and history, reprocessing policy |
| Redis (1,12) | Get/set/TTL/invalidate, outage/fallback, rate limit behavior, concurrency, no cross-user leak, critical correctness when unavailable |
| Logs/audit/metrics (12) | Structured log format, request/correlation propagation through broker and worker, redaction, failure logs, audit creation/access/immutability via app, metrics success/failure updates, no high-cardinality PII labels |
| Security (12) | BOLA/cross-department access, JWT attacks, input SQL injection/path traversal/malicious filenames, unsafe content/oversized requests, unsafe queue serialization, error exposure, rate limiting, CORS/proxy restrictions, unsafe production defaults, mock-mode external effects prevention |
| Resource and load smoke (13) | Bounded concurrent uploads and controlled burst, API/register latency, queue behavior, error and duplicate rates, DB session cleanup/pool limits, resource caps/backpressure, measured mock timing with environment description |
| Final QA (14) | Full test suite, coverage, lint, format check, typecheck, Docker build, clean install, actual health, E2E, CI configuration, documentation commands and Part 2 provider handoff |

## 3. Mandatory end-to-end acceptance scenarios

Run against real infrastructure and actual HTTP/worker paths unless a scenario specifically targets a lower-level crash window. Verify persisted state, not just logs.

| ID | Scenario | Required result |
|---|---|---|
| E01 | Authorized single-complaint call | HTTP 202, MinIO object, committed call/job/outbox, confirmed message, worker execution, persisted synthetic transcript, both branches, join, correct mock ticket/department, terminal state, audit |
| E02 | Multiple distinct complaints | Multiple correctly linked complaint/evidence groups and tickets, no duplicates |
| E03 | No complaint | Successful completion, no complaint/ticket |
| E04 | Low confidence | Human review, no automatic routing |
| E05 | Duplicate upload | Repeated/concurrent equivalent idempotent requests produce one call/job/effective ticket; conflicting key rejected |
| E06 | Broker unavailable at registration | Accepted durable registration retains outbox; on restore eventual processing without loss/duplicates |
| E07 | Worker crash in active stage | Terminate worker safely in test environment, restart/recover, fence stale writes, no duplicate effects |
| E08 | Publisher crash after publish before mark | Event redelivers, consumer dedup prevents duplicate artifacts/tickets |
| E09 | MinIO failure during upload | Clear error, recover/reconcile incomplete state, no processing missing audio |
| E10 | Invalid provider output | Contract rejects invalid data; appropriate bounded retry/failure/review, no unsafe routing |
| E11 | Unauthorized department access | No unrelated tickets, complaints, evidence or full recording via list/detail/download |
| E12 | Branch completion race | Concurrent classification/extraction completion, one effective aggregation, no premature routing |
| E13 | Retry after successful ASR | Failed downstream stage retried, prior successful transcription not unnecessarily repeated |
| E14 | Restart and persistence | Restart services, persisted calls/jobs/transcripts/complaints/tickets remain available and pending work recoverable |
| E15 | Clean isolated installation | Empty test volumes, documented setup, migrations/bucket/realm/seed, backend/workers, authenticated end-to-end processing succeeds |

## 4. Automation requirements

Implement commands `make test`, `test-unit`, `test-integration`, `test-api`, `test-contract`, `test-security`, `test-resilience`, `test-e2e`, `lint`, `format-check`, `typecheck`, `coverage`, `smoke-test`, `verify`, plus setup/build/up/down/restart/logs/migrate/seed/health/format. Define pytest markers and test isolation. CI runs locked install, lint, formatting, typecheck, tests, coverage, image build and E2E where supported; separate infrastructure-enabled jobs if needed. Never report remote CI success without execution.

## 5. Evidence and regression tracking

Record exact commands, exit codes, test counts, coverage, skips and reason, relevant logs, environment/config version, limitations in `implementation-progress.md` and final report. Every reproduced bug should get regression coverage where practical. Distinguish implemented vs tested vs unverified. Performance results must clearly identify mock workloads and hardware; no inference-capacity claim. Final acceptance requires all applicable mandatory gates, not merely green unit tests.
