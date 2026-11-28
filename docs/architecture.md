# Architecture for Part 1

**Status** Revised architecture approved November 27, 2026. See the implementation progress log for gate status. The [original specification](part1-specification.md) governs scope. The conditionally authorized SeaweedFS substitution in [ADR 004](architecture-decisions.md#adr-004--private-s3-storage-on-seaweedfs) governs references to the original MinIO requirement.

## 1. Components and deployment

```mermaid
flowchart LR
    Client[Development client or future integration] --> Edge[Edge Nginx]
    Edge --> API[FastAPI API]
    Edge --> IDP[Keycloak OIDC]
    API --> DB[(PostgreSQL application DB)]
    API --> Cache[(Redis)]
    DB --> Publisher[Outbox publisher]
    Publisher --> Broker[RabbitMQ]
    Broker --> Audio[Audio workers]
    Broker --> Text[Text workers]
    Broker --> Routing[Routing workers]
    Audio --> DB
    Text --> DB
    Routing --> DB
    Maintenance[Maintenance] --> DB
    API --> S3[Private Nginx S3 proxy]
    Audio --> S3
    Maintenance --> S3
    S3 --> Weed[(SeaweedFS persistent volume data)]
    Weed --> FilerDB[(PostgreSQL filer DB)]
    IDP --> IDPDB[(PostgreSQL Keycloak DB)]
```

Use a single modular application package and shared application rules for API and workers. Place API, application logic, SQLAlchemy and adapters, typed AI contracts and workers in `src/support_ai` modules. Keep Alembic, Compose/configuration and pytest at repository level. Use real prefork worker processes with process-owned sync database engines, and async SQLAlchemy sessions in the API. Limit total PostgreSQL connections across services and replicas and keep transactions short. The [implementation plan](implementation-plan.md#2-toolchain-and-deployment-baseline) lists pinned tools, dependencies and images.

| Service | Deployment and trust boundary |
|---|---|
| Edge Nginx | Public development endpoint on loopback only, default 18080. Enforce body/time/rate limits and trusted proxy headers. Restrict OIDC forwarding to the configured realm paths. Exclude management, metrics and detailed dependency endpoints. |
| FastAPI | Validates and registers uploads, serves protected reads and domain commands. Offloads bounded media probes and synchronous storage calls. Handles no inference on a request. |
| PostgreSQL, Redis | PostgreSQL owns business state. Use dedicated application, Keycloak and filer databases and credentials. Apply DDL through a serialized one-shot migration job. Redis carries temporary rate counters and safe short-lived catalog cache only. |
| Keycloak | Development realm, browser public client using authorization code with PKCE, and allowlisted service clients using client credentials. Bootstrap only local/test identities. |
| SeaweedFS, storage init, private proxy | Single SeaweedFS server over persistent master/volume data and dedicated PostgreSQL filer metadata. Only init and the S3 proxy reach the storage plane, with PostgreSQL access on a private interface. Storage clients reach the S3 proxy from a separate private network. No host storage port. |
| RabbitMQ, outbox publisher | Explicit exchange and three quorum queues on a private vhost, with a separate private quarantine queue. Bootstrap bindings outside pending publishes. Restrict publisher, consumer and topology-management credentials. |
| Audio, text and routing workers | Queue-specific prefork commands from the shared image. Access only required services. Start with concurrency 1/2/1 and prefetch multiplier 1. |
| Maintenance | Single active sweep per duty using a PostgreSQL advisory lock on a dedicated connection, with bounded work batches and tokenized claims. Reuse domain transition services for recovery. |

Configure a single validated `DATABASE_URL` with `postgresql+psycopg`, a per-service credential and explicit pool limits, and one `RABBITMQ_URL` as canonical. Configure `S3_ENDPOINT_URL`, region, private bucket, file-backed credentials, and bounded SDK I/O deadlines. Separate exact public issuer, accepted audience and clients, and fixed internal JWKS URL. Configure upload bytes/duration, temporary storage, concurrency, lease and retry budgets, queue limits, cache TTL, log level and trusted proxies. Reject unsafe test targets and production settings, including mock mode. Restrict service egress to required internal dependencies. Keep secret values out of logs, Git and command examples.

Bring up infrastructure with health checks. Run storage, broker and realm init after their dependencies. Apply app migrations and idempotent seed before app processes. Use the M2 infrastructure selector to bring up and qualify dependencies before the app schema exists. Liveness checks the process. Readiness checks PostgreSQL and schema compatibility. The internal dependency view reports degraded capabilities. Broker outages delay work while PostgreSQL and storage can still accept within capacity. Uploads fail closed if required Redis abuse controls are unavailable. Reads bypass unavailable cache and retain proxy limits. Test isolated Compose projects with distinct credentials, databases, buckets, vhosts, volumes and networks. Document graceful shutdown and retain persistent state through ordinary restarts.

## 2. PostgreSQL data and transaction invariants

Use native UUIDs for public resources, UTC `timestamptz`, restrictive history references and typed JSONB for versioned payloads and policy documents. Enforce required fields at database and schema boundaries. Index parent and scope columns, active assignments, policy activation, due work, leases, and list/filter cursors. Use optimistic versions for exposed mutations and a separate short transaction for each stateful operation.

| Records | Relationships and constraints |
|---|---|
| `users`, `roles`, `user_roles`, `user_departments`, `ingest_sources` | Unique verified `(issuer, subject)`, stable role codes, active users, unique role and membership links and FKs. Service subjects bind to allowlisted clients and source namespaces. Serialize changes affecting the last active administrator. |
| `customers`, `calls`, `audio_files`, upload attempts, `idempotency_keys` | Customer and call share a source checked by FK when a customer is present. Calls have owner, source, optional customer and source-local external identity. Partial unique `(source_id, external_call_id)`. One logical original per finalized call. Attempts have UUID, lease token, status and unique bucket/key. Keep original filename metadata, container, codec, size, duration, rate, channels, SHA-256 and availability. A restore changes the storage generation and retains old physical references. Store scoped key, canonical fingerprint, state and result reference. Successful registration bindings live with their calls. |
| `departments`, `routing_policies` | Unique immutable department codes, Persian names/descriptions, responsibilities, routing instructions, active flag and timestamps. Activation points to an immutable version and has a unique active marker. Preserve old definitions and decisions. Serialize activation and check live activity at routed effects. |
| `processing_jobs`, `processing_stages`, `stage_attempts`, `processing_artifacts` | A call has numbered runs and at most one in `QUEUED`, `PROCESSING` or `NEEDS_REVIEW`. A reprocess links to a parent run. Pin audio identity/digest, pipeline, provider artifacts/config and policy. Unique stage name per run, unique successful artifact per stage/kind, retry epoch and attempt, dispatch generation, lease and fencing token. Index due, lease expiry and status. |
| `transcripts`, `transcript_segments`, `model_predictions` | One immutable original transcript per successful ASR run. Original and normalized text are separate. Unique segment order per transcript, bounded original-audio timestamps, speaker/role and nullable confidence. Predictions retain immutable provenance and call-level scores with optional complaint-level linkage. Use composite run/transcript keys for evidence integrity. |
| `issues`, `complaints`, `complaint_evidence`, `department_assignments` | A stable issue belongs to one call. Candidate complaint identity is `(job_id, extraction_id)` with a nullable same-call issue link until resolved. Corrections append revisions. Evidence references original segments from the candidate's transcript, with composite FKs and optional zero-based, end-exclusive Unicode code-point spans. Approved views expose only eligible revisions. Assignment rows belong to a linked issue and preserve provenance and validity intervals. Partial uniqueness enforces one current primary and one current link per department per issue. |
| `tickets`, `ticket_status_history`, `human_reviews`, `review_actions`, `notifications` | Unique database-sequence ticket number and one ticket per issue. Store assignee, priority, state, optimistic version and timestamps. Derive department owner and scope from current assignments. Reviews reference a run and optionally a candidate within that run, with one review per disposition target and optional assigned reviewer. Append actions and ticket/assignment history including actor, time and reason. Synthetic notification intent is unique per ticket/event and terminal after persistence. |
| `outbox_events`, `processed_events`, `audit_logs` | Unique event UUID and `(stage_id, dispatch_generation)` for dispatch. Persist transport state, token/lease, due time, send counts and last confirm metadata. Partial indexes cover due and expired rows. Unique `(consumer_scope, event_id)`. Insert markers with durable outcomes. Audit is append-only through insert-only runtime privileges, with scoped reads and safe actor/resource/correlation metadata. |

Migrate identity/catalog, ingestion, workflow/artifacts and ticketing in dependency order. Use Alembic rather than runtime schema creation. Test supported upgrades/downgrades, and document destructive or irreversible paths. Keep the ten illustrative departments and policy v1 seed idempotent so later department edits and policy activations survive repeated runs.

| Code | Persian display name | Illustrative responsibility |
|---|---|---|
| `sales` | فروش | ثبت سفارش و شرایط فروش |
| `finance` | مالی | پرداخت، صورتحساب و بازگشت وجه |
| `logistics` | حمل‌ونقل | تأخیر، مفقودی و آسیب حمل |
| `production` | تولید | فرایند تولید محصول |
| `quality_control` | کنترل کیفیت | نقص و مغایرت کیفی |
| `technical_support` | پشتیبانی فنی | نصب، استفاده و عیب‌یابی |
| `after_sales` | خدمات پس از فروش | گارانتی، تعمیر و تعویض |
| `warehouse` | انبار | کسری اقلام و مغایرت محموله |
| `customer_relations` | امور مشتریان | رفتار و کیفیت پاسخ‌گویی |
| `it` | فناوری اطلاعات | وب‌سایت، حساب و سامانه‌ها |

`other`, `insufficient_information` and `no_complaint` are non-routing outcomes. Real taxonomy and company policy remain open inputs.

## 3. REST and authorization

Use `/api/v1`, ISO-8601 timestamps with offsets, and explicitly typed input and response projections. Cursor lists default to 25, cap at 100, and use `(created_at, id)` descending or an allowlisted ascending order. Bind cursors to resource, filters and sort. Apply authorization before projecting or counting, including on nested endpoints and retry/replay results.

| Resource | Endpoint inventory and principal behavior |
|---|---|
| Health | `GET /health/live`, `/health/ready`, `/health/dependencies`, `/metrics` outside API prefix. Detailed dependency and metrics access is internal or explicitly authorized. |
| Customers | `POST/GET /customers`, `GET/PATCH /customers/{id}`. Create `201`. Archive without removing call history. Filter by source/activity. |
| Departments and policies | `POST/GET /departments`, `GET/PATCH /departments/{id}`, `POST/GET /routing-policies`, `GET /routing-policies/{id}`, `POST /routing-policies/{id}/activate`. Preserve department codes and snapshots. |
| Calls and audio | `POST/GET /calls`, `GET /calls/{id}`, and `/audio`, `/transcripts`, `/complaints`, `/processing-status` under the call. Multipart registration uses one `audio` part, a timezone-aware `recorded_at`, optional `customer_id` and `external_call_id`, and a development-only authorized mock scenario. Resolve source server-side. Return replayable `202` with `call_id`, `job_id`, `status: "queued"`, `message` and a status `Location`. Filter by allowed source/customer/run state/date. Audio is `200` or single-range `206`. `POST /calls/{id}/reprocess` returns `202` with lineage. |
| Jobs | `GET /jobs`, `GET /jobs/{id}`, `GET /jobs/{id}/stages`, `POST /jobs/{id}/retry` and `/cancel`. Retry `202`, cancel `200`. Expose scoped state, safe errors, timestamps and filters. |
| Complaints | `GET /complaints`, `GET /complaints/{id}` with `/evidence` and `/predictions`. Filter by authorized department, call and resolution. Use safe slices and restrict full prediction maps. |
| Tickets and reviews | `GET /tickets`, `GET/PATCH /tickets/{id}`, `POST /tickets/{id}/assign` and `/transition`, `GET /tickets/{id}/history`. `GET /reviews`, `GET /reviews/{id}`, `POST /reviews/{id}/assign`, `/approve`, `/correct`, `/reject`. Review assignment is a manager command with nullable reviewer ID, expected version and reason. Mutations return the updated resource and enforce resource scope and state. |
| Users and audits | `GET /users/me`, `POST/GET /users`, `GET/PATCH /users/{id}`, `GET /audit-logs`. Provision verified Keycloak subjects, manage active status and scoped roles, and expose sanitized filtered audit reads. |

Require `Idempotency-Key` for creates and command POSTs. Fingerprint the operation, resource and canonical payload under the principal's scope. Check current capability and resource scope before replaying a result. Atomically bind results with command effects. Retain compact registration bindings for the call lifetime. Use a configurable 24-hour default for other replay records and guard state changes using expected versions. Require reasons for state, assignment and review decisions. Use a shared `{"error":{"code":"…","message":"…","request_id":"…","details":{}}}` envelope, including proxy errors where applicable. Use `400` for malformed framing, `401` for invalid auth, `403` for missing capability, `404` for inaccessible resources, `409` for stale/in-progress/conflicting commands, `413` for byte limits, `415` for unsupported media, `416` for unsupported ranges, `422` for invalid structured input, `429` for rate limiting and `503` for temporary service dependencies or admission saturation. Use `Retry-After` when a transient admission or in-progress outcome is retryable.

Verify access tokens with exact configured issuer, API audience, expiry, issued-at time, subject, allowed client, supported access-token type and RS256 with issuer keys. Use a fixed internal JWKS endpoint, timeouts, bounded TTL/stale use and single-flight refresh with cooldown for unknown keys. Reject user-supplied key sources and verify browser and service token semantics on real Keycloak. Resolve verified issuer/subject to an active local user. PostgreSQL owns application roles, source grants and memberships. Recheck authority in mutating operations and on each new protected request. Use a five-minute development access token lifetime to bound upstream revocation delay. Local disablement applies to the next authorized request. Audit access to full transcripts and recordings.

| Role | Default development scope |
|---|---|
| `super_admin` | Identity, membership, catalog, policies, support data and operations with privileged audit. |
| `support_manager` | Global support data and full audio/transcripts, customer/catalog/policy operations, job commands, routing and ticket operations, review assignment and resolution. |
| `department_manager` | Current department-scoped tickets and complaint projections. Can assign and transition for own primary department within the role grant. Supporting assignment grants read only. |
| `department_employee` | Same limited views. Only permitted transitions for tickets assigned to that employee with a current primary department grant. |
| `ai_reviewer` | Assigned open reviews, their authorized evidence and decisions, and scoped approve/correct/reject. Full audio/transcript access needs a separate permission. |
| `auditor` | Sanitized audit and entity metadata. |
| `ml_engineer` | Allowed synthetic artifacts, provenance and diagnostic projections without original recordings or identity/routing mutation. |
| `integration_service` | Register and replay commands for its configured source and read its permitted registration/job projection. |

Department projections use only approved complaint-specific text and evidence. Unreviewed or mixed spans, generated prose, full prediction maps, unrelated complaints, audio, customer contact details, histories and counts are checked for scope and sensitive fields. Changing reviewer assignment, membership or department eligibility affects subsequent requests. Record reviewer assignment and changes as audit events.

## 4. Storage and registration protocol

The adapter uses boto3 SigV4 path-style requests and stable opaque references. It owns conditional streaming writes, metadata reads, authorized ranged reads, paginated listing and deletion. Storage initialization uses a separate identity and sets public access blocking, filer and volume signing, per-bucket volume write sync, and a durable PostgreSQL filer database. Verify the effective data sync and metadata commit configuration on the pinned image. Deny all unused control and auxiliary endpoints in the runtime proxy, keep the signed host and URI intact, and test route and policy enforcement independently. Enable only the shared data operations, including multipart and presigned GET for qualification. Never mount bootstrap credentials into runtime clients. Keep an explicit trusted scope for cleanup deletions.

1. Authenticate without declaring a form body and apply rate and concurrency admission before explicit bounded multipart parsing. Cap total ASGI bytes including chunked bodies, allow one original and bounded fields, and spool privately with quota and cleanup. Match proxy caps, validate actual format using bounded `ffprobe` and decode, and compute size and SHA-256. Run probes with allowlisted codecs/protocols, no shell, finite output, CPU/memory/time limits and subprocess cleanup. Read [development limits](implementation-plan.md#original-audio-and-s3-compatibility) for the advertised profile.
2. In a short DB transaction, resolve principal/operation/key and source/external ID jointly. Compare canonical fingerprint and scope before returning any prior response. For a new operation reserve a logical call, a fresh leased upload attempt, and key `calls/YYYY/MM/DD/<call_id>/original/<attempt_id>.<ext>`. Equivalent active requests give `409` with retry guidance. Conflicting existing identities give `409` without side effects or unrelated identifiers. Unique-key losers resolve the canonical rows again before responding. Count active uploads and queued/processing jobs together under transactional capacity admission, including reprocess and manual retry when they add work.
3. Perform one bounded conditional PUT with explicit checksum and confirm actual size and SHA-256 by streamed readback. Recheck token, current attempt and lease under lock. Commit the available original, first job and stages, initial outbox event, audit and replay result together. Return `202` after commit. A lost response replays the registration under the same current scope. Object and database writes form two separate commit boundaries.
4. Maintenance fences an expired attempt before deletion. Recheck finalized references and allow a grace interval. Keep tombstones and rediscover late writes through bounded paginated inventory. Surface untracked keys for authorized cleanup. Mark a referenced generation missing or corrupt only after confirmation with the proper credential. Treat timeouts, storage outage and denied access separately. Restore only the exact validated digest to a fresh physical key and compare-and-set the logical generation. Preserve metadata history and earlier outcomes.
5. Serve original byte ranges via the authorized API with bounded reads, `Cache-Control: private, no-store`, safe content disposition and `nosniff`. Check access before reading numbers or bytes from storage, close streams on disconnect, and audit access. Presigned URLs are verified in private storage tests. The API uses request authorization for playback.

## 5. Broker, outbox and execution

Declare a durable direct exchange and three persistent single-node quorum work queues with queue-specific routing keys. Map audio validation/ASR to `audio`, classification/extraction/summarization to `text`, and aggregation through ticket and review effects to `routing`. Preprocessing/diarization are optional skipped stage records in Part 1. Normalization is a text projection produced with the transcript. The routing queue has one durable routing stage for deterministic aggregation, alignment, validation and application of effects. Preserve the separate result artifacts. Persist notification intents with ticket effects.

Use Celery protocol v2 and versioned, bounded JSON containing `schema_version`, event ID, stage ID, generation, job ID, call ID, time and correlation/causation IDs. Use event ID as Celery task ID. Reconstruct current inputs from PostgreSQL. Queue configuration is bootstrapped explicitly and tested to route each key once to its intended queue. Use reject-publish overflow, finite delivery limits and tested at-least-once dead-letter transfer to a private quarantine destination. Watch queue pressure, oldest actionable outbox records, retained dead letters and overdue leases.

| Situation | Durable and broker action |
|---|---|
| Schedule new stage or execution retry | Business transaction commits state and one outbox row for current dispatch generation. An execution retry increments generation. |
| Publish and confirm | Claim bounded due batches by `FOR UPDATE SKIP LOCKED` with a publisher lease and token. Network outside the transaction. Serialize one mandatory publish per channel. Require broker ACK and absence of return, then mark by token. Retry NACK or return with backoff. Close uncertain channel and retry with the same event ID. |
| Confirmed but never claimed | Lock job, stage and row. If still queued for the same generation and eligible after the watchdog delay, re-arm the existing row with unchanged event ID and a bounded retry rate. Never replace an in-flight claim. Hot recovery stays bounded during a slow queue. |
| Valid delivery | Validate task, queue and strictly allowlisted references against database state. Claim an eligible stage, increment attempt, and commit lease/token before external work. Renew lease via short transactions. At outcome lock and recheck active job, generation, token and fresh database time. Commit artifacts, processed marker, state/effects and next outbox entries together. Then ACK. |
| Duplicate, stale or ambiguous delivery | ACK after verifying a committed outcome, stale generation or another current owner. Avoid adding a processed marker for work still in progress. Re-read authoritative state after an ambiguous commit. If the database is unavailable before recording an outcome, reject to quarantine without immediate requeue. Reconcile expired running and never-claimed work even when the broker no longer holds the original. |
| Timeout, poison, exhaustion and manual retry | Use bounded soft/hard deadlines, late ACK, tested worker-loss behavior and disabled result backend, automatic Celery retry and canvas. Configure JSON-only content, bounded payloads and sanitized decode/unknown-task paths. Persist retry and exhaustion outcomes, safe errors and quarantine metadata. Only database state can schedule an audited authorized retry. Raw quarantined payloads have restricted access and bounded test retention. |

Use `READ COMMITTED` with a separate lock statement before reading branch completions. Lock call before job for run commands and routing effects, then job before stage for claims, outcomes, cancellation and recovery. Take department/assignment rows in a consistent order before committing live effects. Keep network and inference outside database locks. Use the retry, heartbeat and deadline defaults in the [implementation plan](implementation-plan.md#postgresql-message-delivery-and-recovery). RabbitMQ confirms are transport evidence. Exactly-once business delivery is neither assumed nor promised.

| Entity | State and guards |
|---|---|
| Job | `RECEIVED → QUEUED → PROCESSING → COMPLETED / NEEDS_REVIEW / FAILED`. Accepted jobs begin in durable `QUEUED`. The last closed review moves `NEEDS_REVIEW → COMPLETED`. Eligible manual retry moves `FAILED → QUEUED` if the call has no other active run. Cancellation of queued/processing work fences its stages and is legal before ticket or review effects commit. Completed and cancelled jobs remain historical. |
| Stage | `PENDING → QUEUED → RUNNING → SUCCEEDED / RETRY_PENDING / FAILED`. Due retries requeue a new generation. Record `SKIPPED` with distinct optional or failed-dependency reasons. Reopen only eligible failed and dependency-blocked work. Cancellation marks non-completed work `CANCELLED`. Immutable successful material survives. |
| Review | `OPEN → APPROVED / CORRECTED / REJECTED`. Assignment changes are allowed while open. Resolve with authorization, expected version and reason. Approval uses a validated proposal. Correction appends a revision and explicit ticket disposition. First committed closing action wins. |
| Ticket | `OPEN → ASSIGNED → IN_PROGRESS ↔ WAITING_FOR_CUSTOMER → RESOLVED → CLOSED`. Allow `RESOLVED → IN_PROGRESS` for reopening and privileged `OPEN/ASSIGNED → REJECTED`. Closed and rejected are terminal. Reassignment appends history and clears incompatible assignees. |

## 6. Parallel analysis, routing and future interfaces

The ASR stage writes one versioned original transcript and original-audio segment coordinates, with a separate normalized projection. That commit schedules classification and extraction. Mizan-style classification consumes only original text/segments and a pinned policy. The separate LLM-style extraction consumes the same immutable original transcript. Summarization can depend on extraction and uses original source evidence. A required summary must validate references before joining. Summary prose is presentation material and contributes no decision facts. An empty extraction explicitly skips summarization.

Under the job lock, inspect persisted branch completion and schedule one routing stage when required artifacts are ready. Let independent runnable work settle after a required branch failure and record affected dependents. A retry reopens only eligible work and keeps sibling outputs and provider versions. Deterministic fixture alignment uses original evidence with independent decision scores, and keeps original call-level predictions. Never duplicate call-level labels across all extracted complaints. Route only eligible validated unresolved complaints. Agreed no-complaint completes uneventfully. Disagreement, unsafe evidence, low confidence, unknown or insufficient information, resolved issues and inactive departments enter review. Contract-incompatible payloads fail their producing stage.

Apply stable issue links, candidate/complaint evidence, eligible assignments, ticket/review outcomes, synthetic intent and audit in one fenced transaction. Valid complaints can route while other complaints in the run need review. Reprocessing creates an immutable version, sends all candidates to review and keeps prior history. A reviewer can link a same-call issue. A support manager records an explicitly distinct issue under the call lock and expected version. Linking a new revision preserves the ticket ID. Any status or assignment change uses the authorized ticket transition. Database uniqueness gives one ticket per canonical issue using the stable issue ID.

The [Part 2 integration guide](part2-integration-guide.md) defines the versioned provider contracts and future adapter seams. Part 3 uses the stable OpenAPI and entity IDs, source namespaces, protected byte ranges and durable event references. Split storage masters, filers, volume servers and S3 gateways later behind the same adapter. Distributed failover, backup and restore, HA, TLS topology and production capacity require separate verification.

## 7. Observability and data handling

Use structured logs, request/correlation IDs propagated across queue and worker, bounded Prometheus labels and internal metrics for request and stage outcomes, durations, retries, queue/outbox age, confirmed missing audio, quarantine and reviews. Do not log secrets, URLs with credentials, unsafe exception payloads, filenames or transcript bodies. Use insert-only audit for registration, original access, user/department policy changes, ticket/review actions, and retry/reprocessing. Restrict CORS and trust only the configured proxy chain. Document TLS, storage and DB backup/restore and retention policy responsibilities. Use only isolated synthetic data until the future policy and production gates are approved. The [test plan](test-plan.md) covers resource bounds, cross-system failure, visibility and persistence.
