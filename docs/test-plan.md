# Part 1 test plan — mandatory verification requirements

**Status** Revised test specification approved November 27, 2026. Gate execution and observed evidence belong in [implementation progress](implementation-progress.md) and the [final verification report](final-verification-report.md).

## 1. Test infrastructure and quality gates

Use pytest, pytest-asyncio, HTTPX and isolated Docker Compose. Unit tests may mock providers. Real integration requires PostgreSQL, RabbitMQ, Redis, SeaweedFS, Keycloak, Nginx and live prefork Celery workers. SeaweedFS qualification supersedes the provider name in the original MinIO requirement and preserves every storage acceptance gate. SQLite, mocked S3 and Celery eager tests are insufficient for those gates. E2E starts with authenticated HTTP through Nginx and ends with durable asynchronous results. Use synthetic Persian text and audio and no GPU or production data. Generate distinct Compose project identifiers, databases, bucket, vhost, identities, credentials, ports and volumes. Verify project ownership and explicit test flags before any fault injection, reset, kill, deletion or queue mutation. Use repeatable fixtures, test barriers and bounded polling, and assert persisted state and exact effects.

Put unit, API, provider-contract, security, real-infrastructure, resilience and end-to-end tests under `tests/unit`, `tests/api`, `tests/contract`, `tests/security`, `tests/integration`, `tests/resilience` and `tests/end_to_end`. Shared fixtures in `tests/conftest.py` and `tests/fixtures` generate bounded audio, Persian transcripts and evidence, principals, isolated resources and test-only fault controls. Use the relevant `m01`–`m14` milestone markers and `e01`–`e15` scenario markers. Run `make test PYTEST_ARGS='-m mNN'` for a milestone and `make test PYTEST_ARGS='-m eNN'` for an acceptance case. Keep `make test` deduplicated. `make verify` fails if a required suite collects zero tests, is skipped or fails. Record the boundary any test double replaces.

For every component: define expected outcomes, write tests, implement, execute focused tests, inspect failures, fix, rerun focused + regression tests, record evidence, then proceed. Mandatory failures block dependent milestones. Environmental blockers must be marked unverified; continue independent work only. No invented results, hidden failures, weak assertions or unjustified skips. Target >=85% meaningful application line coverage and >=90% for critical business/state/auth/routing/outbox/idempotency logic; measure branch coverage where feasible, document gaps. Never equate coverage with lack of bugs.

## 2. Detailed test matrix

Every item below is a required test case or test family where applicable. Combine parameterized tests when helpful; ensure traceability to requirements.

| Component / stage | Required verification |
|---|---|
| Settings (1) | Valid load, missing required values, invalid DB URL/numeric values/environment, env-specific behavior, unsafe production defaults/secrets, mock rejection in production, prevention of test-to-production connections, secret redaction |
| Project and API baseline (1) | Import, app startup/shutdown, dependency lifecycle, error envelope, request IDs, OpenAPI generation, lint/format/type checks |
| Infrastructure (2) | Pinned image build, SeaweedFS signature and platform, container health, PostgreSQL/Redis/RabbitMQ connectivity, SeaweedFS bucket init and repeat, OIDC discovery, migrations and worker connectivity once available, API dependency readiness, restart persistence, clean installation, Nginx routing/limits, restricted internal ports. Run the storage qualification below before exposing app uploads. |
| Database (3) | Empty DB migration, supported downgrade/upgrade, FK/unique/check constraints, required fields, invalid relationships, 1:N/N:M, transactions/rollback, concurrent updates, duplicate ticket/external call prevention, repository CRUD, pagination/filter, Persian Unicode, UTC, JSONB, transcript/model history, session cleanup |
| Authentication (4) | Valid JWT, missing/expired token, invalid signature/issuer/audience/algorithm/type, JWKS cache/rotation, real Keycloak login/token flow, user mapping, revocation/provisioning policy, unsafe token rejection |
| Authorization (4,11,12) | Every role/resource permission; least privilege, cross-department detail/list denial, complaint evidence and full audio restrictions, admin denial, privilege escalation, reviewer permissions, integration service without admin access, audit access |
| Customer/department/policy (5) | CRUD, missing/duplicate codes, Persian text, filtering, activation/deactivation, preserve historical references, routing inactive rejection, example seeds idempotent, non-department outcomes, policy snapshots/history, unauthorized modification |
| Audio and storage (6) | Valid WAV and each advertised format, empty/oversized/too long/unsupported/corrupt/spoofed MIME, malicious filename/path, safe key, SHA-256 and metadata, authenticated retrieval and range reachability with real SeaweedFS, auth before parse and before storage access, permission revocation, dependency and post-PUT DB failures, timeout and disconnect, abandoned/orphan/missing object recovery, active upload cleanup races, concurrent resource bounds and no enqueue before durable object. Signed URL scope, expiry and reachability are tested through the private gateway in M2. |
| API idempotency (6,7) | Same key and payload replay, conflicting payload, caller/operation scope, concurrent duplicates, external ID dedup, canonical identity collision, same bytes on distinct calls, restart or lost 202 between requests, fingerprint includes audio/metadata/scenario, in-progress and expiry/recovery behavior, retained successful registration binding and reauthorization. |
| All REST endpoints (4–12) | Success, missing/invalid fields/UUID, not found, duplicate, unauthorized/forbidden, resource-level isolation, state errors, pagination/filter/sort/caps, DB/dependency failure, status codes, error envelope, response schemas, Persian text. Exercise every exposed mutation and relevant list/detail endpoints. |
| Job and stage state (7,8) | Valid and invalid transitions, retries/terminal state, cancellation semantics, concurrent claims, heartbeat/lease, stale recovery/fencing, stale execution token rejection, output persistence, resume last success, explicit reprocessing version/lineage, retry against a newer run, open review occupies active slot and cancellation versus final effect. |
| RabbitMQ (7) | Exchange/queue/binding, real publish/consume, routing/isolation, persistent configuration, confirms/unroutable detection, ack, invalid JSON/schema, actual Celery envelope compatibility, duplicate delivery, broker restart/reconnect, DLQ/quarantine, no audio binary or unsafe serialization |
| Outbox (7,8) | Atomic business/outbox commit/rollback, confirm before marking, ACK with mandatory return, NACK, channel loss, broker unavailable, retry, crash before publish, crash after confirm before mark, duplicates, concurrent publishers, stale claim recovery, re-arm of confirmed but unclaimed original event, bounded slow-queue behavior, consumer dedup with durable effects, eventual processing, no duplicate tickets, no lost downstream transitions. |
| Celery workers (8) | Real worker start/task registration, queue-specific tasks, success, transient/permanent error, bounded retry and jitter, soft/hard timeout, retry exhaustion, worker termination/restart, database outage before claim and after claim, effects committed before ACK loss, fork-safe sessions, concurrency/prefetch, preserve earlier success, DLQ, decode/unknown-task redaction, graceful shutdown. |
| Failure recovery (7,8) | Transient/permanent/validation/security/dependency/resource-exhausted/unknown failure policy; poison messages terminate; manual retry authorization; stale job reconciliation; duplicate DLQ replay harmless; retry owner prevents double scheduling; no sensitive error payload |
| AI contracts and mocks (9) | Typed schemas, required fields, finite scores/ranges, choice versus multi-label semantics, optional confidence, invalid departments, evidence cross-call/version rejection, deterministic scenarios, pinned model and policy provenance, original transcript input, summary-independent classifier input and routing facts, independently replaceable provider interfaces. |
| Parallel pipeline (10) | Successful real async pipeline, both branch completion orders, summarization delay, each branch failure/retry, restart mid-branch, duplicate completion, concurrent join, exactly one effective aggregation, no premature join, optional-stage handling, no/multi-complaint, review/ticket and artifact persistence |
| Tickets/reviews (11) | Unique numbering, zero/one/many tickets, stable issue dedup across runs, primary/supporting assignments, inactive rejection, no/unknown complaint behavior, valid/invalid status transitions, assign/approve/correct/reject, low-confidence review, unassigned and revoked reviewer access, reassignment/concurrent edits, original predictions and history, reprocessing linkage with changed extraction IDs. |
| Redis (1,12) | Get/set/TTL/invalidate, outage/fallback, rate limit behavior, concurrency, no cross-user leak, critical correctness when unavailable |
| Logs/audit/metrics (12) | Structured log format, request/correlation propagation through broker and worker, redaction, failure logs, audit creation/access/immutability via app, metrics success/failure updates, no high-cardinality PII labels |
| Security (12) | BOLA/cross-department access, JWT attacks, input SQL injection/path traversal/malicious filenames, unsafe content/oversized requests, unsafe queue serialization, error exposure, rate limiting, CORS/proxy restrictions, unsafe production defaults, mock-mode external effects prevention |
| Resource and load smoke (13) | Bounded concurrent uploads and controlled burst, API/register latency, queue behavior, error and duplicate rates, DB session cleanup/pool limits, resource caps/backpressure, measured mock timing with environment description |
| Final QA (14) | Full test suite, coverage, lint, format check, typecheck, Docker build, clean install, actual health, E2E, CI configuration, documentation commands and Part 2 provider handoff |

## 3. SeaweedFS qualification and review regression cases

| Gate and location | Cases and persisted evidence |
|---|---|
| M2 · `tests/integration/test_storage_qualification.py` | Inspect the signed pinned image and effective write-sync rule, durable filer DB settings and persisted volumes. With the locked boto3/botocore pair, create and reinitialize the private bucket. Prove anonymous and invalid signature denial, scoped read/upload/maintenance access, cross-bucket/prefix denial and denied runtime public ACL, bucket policy and administrative writes. Verify runtime peers cannot reach filer, volume, master, IAM, STS, table/vector and gRPC control surfaces. |
| M2 · `tests/integration/test_storage_qualification.py` | Exercise bounded streamed conditional PUT, including competing creation attempts, HEAD and content metadata, full/range GET, paginated LIST, allowed DELETE, explicit bad SHA-256 and byte-for-byte readback. Exercise multipart create, upload/list parts, complete, list open uploads, abort and verify abandoned parts are gone and no incomplete object appears. Presign from an isolated reachable client and test supported scope, expiry and tampering. |
| M2 · `tests/integration/test_storage_qualification.py` | Abruptly stop isolated storage processes and restart with the same data and filer DB volumes. Verify stored digest and metadata. Record residual device/power-loss risk. |
| M6, M7 · `tests/resilience/test_storage_recovery.py` | Pause before object write and after write before database finalize. At M7 also pause after acceptance and before responding. Test lost reply, delayed write after cleanup saw no key, deletion fences, aged paginated orphan discovery, stale missing checks racing an exact-byte restore, and correct behavior on denied and transient storage reads. |
| M7, M8 · `tests/resilience/test_dispatch_recovery.py` | Live mandatory return plus ACK, NACK, timeout, competing publishers, expired claims, confirmed but unclaimed re-arm with the same event ID, slow backlog and bounded attempts. Inject DB failure before claim and after claim, hard timeout, process loss and failure after effect commit before ACK. Verify one terminal effect and preserved successful outputs. Verify quarantine keeps unsafe payloads out of logs. |
| M4, M6, M7, M11, M12 · `tests/security` and `tests/api` | Race two demotions, use real revoked JWT sessions, and prove scope on list/detail/summary/count, replay, review assignments and all evidence and media projections. Reject unauthorized chunked uploads before app spool allocation. Use slow clients and competing API replicas to verify quota and admission. Deny raw audio range access to department users. |
| M9–M11 · `tests/contract`, `tests/integration` | Hold either branch or summarization at a barrier, reorder concurrent outcomes, retry either after failure and vary only summary wording. Assert byte-identical classifier input, unchanged evidence/routing facts and one committed join. Race reprocessing, retry, review decisions and reassignment. Confirm one ticket for a stable issue with changed extraction IDs. |

## 4. Mandatory end-to-end acceptance scenarios

Run against real infrastructure and actual HTTP/worker paths unless a scenario specifically targets a lower-level crash window. Verify persisted state, not just logs.

| ID | Scenario | Required result |
|---|---|---|
| E01 | Authorized single-complaint call | HTTP 202, verified original SeaweedFS object and digest, committed call/job/outbox, confirmed message, worker execution, persisted synthetic transcript, both branches, join, correct mock logistics ticket/department, terminal state and audit |
| E02 | Multiple distinct complaints | Multiple correctly linked complaint/evidence groups and tickets, one per stable issue. Verify primary and supporting assignment scope. |
| E03 | No complaint | Successful completion, no complaint/ticket |
| E04 | Low confidence | Human review with no automatic routing. Assign and resolve it with original results preserved. |
| E05 | Duplicate upload | Repeated and concurrent equivalent idempotent requests produce one call/job/effective ticket. Reject conflicting keys. The same bytes with distinct business identities can create separate calls. |
| E06 | Broker unavailable at registration | Accepted durable registration retains outbox; on restore eventual processing without loss/duplicates |
| E07 | Worker crash in active stage | Terminate worker safely in test environment, restart/recover, fence stale writes, no duplicate effects |
| E08 | Publisher crash after publish before mark | Event redelivers, consumer dedup prevents duplicate artifacts/tickets |
| E09 | SeaweedFS failure during upload and database failure after object write | Clear error, recover or reconcile incomplete state, no processing of a missing or uncommitted original |
| E10 | Invalid provider output | Contract rejects invalid data; appropriate bounded retry/failure/review, no unsafe routing |
| E11 | Unauthorized department access | Deny unrelated tickets, complaints, evidence, predictions and full recording via list/detail/nested routes or range download. Verify only authorized excerpts for primary and supporting roles. |
| E12 | Branch completion race | Both classification/extraction completion orders, simultaneous commits and a delayed required summary produce one effective aggregation and no premature routing. |
| E13 | Retry after successful ASR | Failed downstream stage retried, prior successful transcription not unnecessarily repeated |
| E14 | Restart and persistence | Restart services, persisted calls/jobs/transcripts/complaints/tickets remain available and pending work recoverable |
| E15 | Clean isolated installation | Empty test volumes, documented setup, migrations/bucket/realm/seed, backend/workers, authenticated end-to-end processing succeeds |

## 5. Automation requirements

Implement commands `make test`, `test-unit`, `test-integration`, `test-api`, `test-contract`, `test-security`, `test-resilience`, `test-e2e`, `lint`, `format-check`, `typecheck`, `coverage`, `smoke-test`, `verify`, plus setup/build/up/down/restart/logs/migrate/seed/health/format. Define pytest markers and test isolation. CI runs locked install, lint, formatting, typecheck, tests, coverage, image build and E2E where supported; separate infrastructure-enabled jobs if needed. Never report remote CI success without execution.

## 6. Evidence and regression tracking

Record exact commands, exit codes, test counts, coverage, skips and reason, relevant logs, environment/config version, limitations in `implementation-progress.md` and final report. Every reproduced bug should get regression coverage where practical. Distinguish implemented vs tested vs unverified. Performance results must clearly identify mock workloads and hardware; no inference-capacity claim. Final acceptance requires all applicable mandatory gates, not merely green unit tests.

Check the complete [original specification](part1-specification.md) alongside [milestone results](implementation-plan.md#4-milestones-and-acceptance-gates). Record evidence for §§4.1–4.2 at M1/M2, §§4.3–4.4 at M3/M5, §4.5 at M2/M6/M7, §§4.6–4.7 at M4–M12, §4.8 at M7/M8/M10, §§4.9–4.10 at M9–M11, §4.11 at M12 and §4.12 and the definition of done at M13/M14. Cross-reference every review finding with its test and result, including negative authorization and recovery evidence.

## Executable acceptance cases

The isolated launcher in [testing](testing.md) supplies project-scoped values to the following targets. Acceptance checks persisted effects through real services.

| Scenarios | Tests |
|---|---|
| E01, E05, E06, E08, E09, E14, E15 | `tests/integration/test_end_to_end.py` covers original SHA-256, four independently authorized uploads, broker loss, after-confirm crash and redelivery, post-restart storage recovery, durable restart, and the clean stack smoke. |
| E02–E04, E10, E11 | `tests/integration/test_ticketing.py` covers distinct and supporting assignments, no complaint, scoped review and approval, unsafe evidence, and role-based access to evidence and ticket history. |
| E05, E08, E09 | `tests/integration/test_registration.py` covers concurrent equivalent idempotency, after-confirm outbox recovery and rollback caused by a database fault after the object write. |
| E07 | `tests/integration/test_worker.py` kills the original prefork child, checks lease recovery and rejects a late stale write. |
| E10, E12, E13 | `tests/integration/test_pipeline.py` covers terminal provider failure, both overlapping completion orders, the summary dependency, and retry while retaining the successful ASR artifact. |

## Independent review regression cases

| Finding | Automated evidence |
|---|---|
| CR-01 | The provider contract rejects an unscored complaint unless it explicitly requires review. Live worker tests use zero and 0.8 policy thresholds. Empty scores fail classification, and a missing matching department score leaves an open review with no ticket. |
| CR-02 | The contract rejects summary text without evidence and references outside the original transcript. A live mixed extraction preserves a grounded summary and routes its valid sibling, while the unsafe candidate has no stored summary or review evidence. |
| CR-03 | The transcript contract rejects contradictory text and preserves Unicode source coordinates. The live ASR regression checks the permanent failure, no transcript row, and no classification or extraction dispatch. |
