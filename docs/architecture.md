# Architecture — Part 1

**Status:** Proposed baseline for planning review; not an implementation report. The planner must validate and refine this document without silently changing the master requirements.

## 1. System architecture

```mermaid
flowchart TD
    C[Call center / future UI] --> N[Nginx]
    N --> A[FastAPI modular monolith]
    A --> P[(PostgreSQL)]
    A --> S[(Private MinIO)]
    A --> R[(Redis cache)]
    K[Keycloak OIDC] --> A
    P --> O[Outbox publisher]
    O --> Q[RabbitMQ]
    Q --> W1[Audio worker]
    Q --> W2[Text worker]
    Q --> W3[Routing worker]
    W1 --> P
    W1 --> S
    W2 --> P
    W3 --> P
    M[Maintenance / reconciliation] --> P
    M --> S
```

API owns synchronous business operations; workers own long processing steps; application services are shared without HTTP calls between monolith modules. Domain, application, persistence, infrastructure adapters, auth, events and AI contracts have explicit boundaries. Use dependency injection/Protocols where replacement or tests justify them. API and workers independently scale. Model servers are future adapters, not required containers now. PostgreSQL is the source of truth; all other critical side effects have explicit recovery. Do not treat a broker outage as lost accepted work.

## 2. Suggested repository layout

```text
customer-support-ai/
├── AGENTS.md
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/{dependencies.py,error_handlers.py,v1/}
│   │   ├── core/{config.py,security.py,logging.py,exceptions.py,middleware.py}
│   │   ├── database/{base.py,session.py,unit_of_work.py}
│   │   ├── modules/{customers,calls,audio,transcripts,complaints,departments,tickets,routing,processing,reviews,users,audit,notifications}/
│   │   ├── infrastructure/{storage,cache,messaging,authentication,observability}/
│   │   └── events/{schemas.py,outbox.py,publisher.py}
│   ├── migrations/
│   └── alembic.ini
├── workers/{celery_app.py,configuration.py,tasks/,services/}
├── ai/{contracts/,providers/base.py,providers/mock/,registry.py}
├── shared/{schemas/,enums/,utilities/}
├── infrastructure/{docker,nginx,rabbitmq,keycloak,minio,scripts}/
├── tests/{unit,integration,api,contract,security,resilience,end_to_end,fixtures}/
├── scripts/{bootstrap.sh,seed_database.py,smoke_test.py,verify_environment.py}
├── docs/
├── prompts/
├── .github/workflows/
├── docker-compose.yml
├── docker-compose.test.yml
├── pyproject.toml
├── uv.lock
├── .env.example
├── .gitignore
├── .dockerignore
├── Makefile
└── README.md
```

Adapt to existing repository and actual packaging conventions; avoid literal empty folders or needless abstraction. Document changes.

## 3. Configuration and infrastructure

Settings: `APP_NAME`, `APP_ENV`, `APP_DEBUG`, `APP_HOST`, `APP_PORT`, `API_PREFIX`, `DATABASE_URL`, `DATABASE_SYNC_URL`, `DATABASE_POOL_SIZE`, `DATABASE_MAX_OVERFLOW`, `REDIS_URL`, `RABBITMQ_URL`, `CELERY_BROKER_URL`, `S3_ENDPOINT_URL`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_BUCKET_NAME`, `S3_REGION`, `OIDC_ISSUER_URL`, `OIDC_AUDIENCE`, `OIDC_CLIENT_ID`, `OIDC_JWKS_URL`, `MAX_AUDIO_SIZE_MB`, `MAX_AUDIO_DURATION_SECONDS`, `ALLOWED_AUDIO_FORMATS`, `WORKER_CONCURRENCY`, `WORKER_PREFETCH_MULTIPLIER`, `TASK_MAX_RETRIES`, `TASK_RETRY_BASE_DELAY`, `AI_PROVIDER_MODE`, `LOG_LEVEL`, `LOG_FORMAT`, `CORS_ALLOWED_ORIGINS`. Add timeouts, upload limits, signed URL expiry, retry/lease limits, maintenance cadence and environment safety checks. Choose one unambiguous canonical configuration where names overlap. Never embed production secrets.

| Compose service | Responsibility |
|---|---|
| nginx | Public development HTTP entry point; body limits, safe headers |
| backend | FastAPI API |
| postgres | Application DB; separate DB/schema and least-privileged user for Keycloak as appropriate |
| redis | Cache/rate limiting only |
| rabbitmq | Durable task transport |
| minio / minio-init | Private objects / idempotent bucket setup |
| keycloak | OIDC realm, clients, development users |
| worker-audio / worker-text / worker-routing | Queue-specific Celery consumers |
| outbox-publisher | Concurrent-safe reliable event publication |
| migration | One-off Alembic upgrade |
| maintenance (if needed) | Stale jobs/claims, upload reconciliation, safe cleanup |

Startup order: infrastructure healthy → migrations and bucket/realm init → seed → backend/workers/publisher → smoke check. Readiness and service dependencies must reflect actual availability. Broker outage must not make durable registration impossible solely due to a global readiness gate; define readiness vs degraded capability explicitly. Graceful shutdown and connection lifecycle are required. Dev-only endpoints and credentials must not become production defaults. Resolve browser-visible Keycloak issuer vs container JWKS URLs and public MinIO URL vs internal endpoint. Use a separate isolated test Compose project, credentials, DB, bucket and broker vhost.

## 4. Database schema baseline

All external IDs UUID, UTC timestamps, explicit FKs and constraints. Index actual query paths, including state, retry time, department, call ID, pending outbox and leases. Plan migration dependency order, row-level locking/optimistic versions, process-safe connection pools and deletion policy. Prefer async SQLAlchemy in API, separate sync sessions in fork-safe Celery workers. Historical records must not be overwritten. Exact field definitions, nullability, constraints and indexes must be finalized during planning.

| Table | Key fields / relationships / invariants |
|---|---|
| customers | id, source/external_id, minimal contact metadata, created/updated |
| calls | id, customer_id (nullable if unknown), source_system, external_call_id, recorded_at, duration, status; unique external ID per source scope |
| audio_files | id, call_id, bucket/key, original_filename, content_type, format, size, sha256, duration, sample_rate, channels, upload_status; unique key |
| transcripts | id, call_id, job/version, original_text, normalized_text, language, synthetic flag, model provenance |
| transcript_segments | id, transcript_id, sequence, speaker/role, start/end_seconds, raw_text, normalized_text, optional confidence; unique sequence within version |
| complaints | id, call_id, job/version, extraction_id, title, summary, requested_action, resolution/priority/status, synthetic flag |
| complaint_evidence | complaint_id, segment_id, optional offsets; evidence must belong to same call/transcript version |
| departments | id, code unique, name, display_name_fa, description, responsibility_definition, routing_instructions, active flag, timestamps |
| routing_policies | id, version, immutable definitions/snapshot, rules, effective dates |
| department_assignments | complaint_id, department_id, primary/supporting, source, policy version, history; one current primary per complaint |
| tickets | id, unique ticket_number, complaint_id, department_id, title, description, priority, status, assigned_to, version, created/updated/resolved_at |
| ticket_status_history | ticket_id, old/new status, actor, reason, timestamp; history append-only via app |
| processing_jobs | id, call_id, run version, pipeline/policy version, state, timestamps; distinguish retry from reprocess |
| processing_stages | id, job_id, name, state, attempt, max_attempts, scheduled_at, started_at, completed_at, heartbeat/lease, worker_id, execution_token, input/output references, error_code/message |
| processing_artifacts | stage_id, schema version, kind, payload or storage ref, checksum/provenance, timestamp; immutable outputs |
| model_predictions | job_id, complaint_id nullable for call-level result, input/output refs, model/prompt versions, decision semantics, scores JSONB |
| human_reviews | job/complaint_id, review status, original/corrected decision references, actor, reason, version, timestamps |
| users | id, issuer + subject unique, profile, active status |
| roles / user_roles / user_departments | role and membership records with unique relationships |
| audit_logs | actor, action, entity, request_id, correlation_id, sanitized changes, timestamp |
| outbox_events | stable event_id, event_type/version, aggregate, payload, status, claim token/lease, attempts, next retry, published_at, error |
| processed_events | consumer scope + event_id unique; completion semantics tied to committed effects |
| notifications | ticket_id, type/channel, status, attempts, synthetic flag; no actual delivery in Part 1 |
| idempotency_keys | caller scope, operation, key, request fingerprint, status, response reference, expiry; scoped unique key |

Relations: customer 1:N calls; call 1:N audio/transcript versions/complaints/jobs; transcript 1:N segments; complaint N:M evidence; complaint 1:N assignments/predictions/tickets; job 1:N stages; stage 1:N artifacts; ticket 1:N history; user N:M roles/departments. Introduce assignment history or explicit reprocessing lineage where needed. Use database uniqueness for retries and per-run stable effect keys; define business policy for preventing duplicated real tickets across new reprocessing runs. Until policy confirmed, a reprocessing result should be reviewable/versioned rather than silently create another active ticket for the same real problem. Do not assume separate model runs have identical extraction IDs.

### Example development departments

| code | Persian display name | Example responsibility |
|---|---|---|
| sales | فروش | ثبت سفارش و شرایط فروش |
| finance | مالی | پرداخت، صورتحساب و بازگشت وجه |
| logistics | حمل‌ونقل | تأخیر، مفقودی و آسیب حمل |
| production | تولید | فرایند تولید محصول |
| quality_control | کنترل کیفیت | نقص و مغایرت کیفی |
| technical_support | پشتیبانی فنی | نصب، استفاده و عیب‌یابی |
| after_sales | خدمات پس از فروش | گارانتی، تعمیر و تعویض |
| warehouse | انبار | کسری اقلام و مغایرت محموله |
| customer_relations | امور مشتریان | رفتار و کیفیت پاسخ‌گویی |
| it | فناوری اطلاعات | وب‌سایت، حساب و سامانه‌ها |

Seed idempotently. Real routing boundaries, especially overlapping responsibilities, require company approval. `other`, `insufficient_information`, `no_complaint` are decision outcomes, not departments.

## 5. API contract inventory

Prefix `/api/v1` unless noted. Finalize OpenAPI schema, authorization, validation, pagination, errors and status codes per endpoint during planning.

| Resource | Endpoints |
|---|---|
| Health | GET /health/live, /health/ready, /health/dependencies, /metrics (outside prefix) |
| Customers | POST/GET /customers; GET/PATCH /customers/{customer_id} |
| Calls | POST/GET /calls; GET /calls/{call_id}; GET /calls/{call_id}/audio, /transcripts, /complaints, /processing-status; POST /calls/{call_id}/reprocess |
| Jobs | GET /jobs, /jobs/{job_id}, /jobs/{job_id}/stages; POST /jobs/{job_id}/retry |
| Departments | POST/GET /departments; GET/PATCH /departments/{department_id}; authorized routing-policy list/create/read/activate |
| Complaints | GET /complaints, /complaints/{complaint_id}, /complaints/{complaint_id}/evidence, /complaints/{complaint_id}/predictions |
| Tickets | GET /tickets, /tickets/{ticket_id}; PATCH /tickets/{ticket_id}; POST /tickets/{ticket_id}/assign, /transition; GET /tickets/{ticket_id}/history |
| Reviews | GET /reviews, /reviews/{review_id}; POST /reviews/{review_id}/approve, /correct, /reject |
| Users | GET /users/me, /users, /users/{user_id}; PATCH /users/{user_id} |
| Audit | GET /audit-logs |

Registration response: HTTP 202 `{ "call_id": "uuid", "job_id": "uuid", "status": "queued", "message": "Call registered for asynchronous processing." }` after durable commit; queued means accepted/pending dispatch, not guaranteed broker delivery. Use consistent envelope `{ "error": { "code": "AUDIO_FORMAT_NOT_SUPPORTED", "message": "...", "request_id": "uuid", "details": {} } }`. Include input caps, stable pagination, correlation IDs, no internal stack traces. Use idempotency header on registration and applicable mutations. Document conflict codes and safe retries.

## 6. Authentication and authorization

OIDC access-token verification: signature/JWKS, issuer/audience/expiry, allowed algorithms and correct token semantics. Separate development realm and users, real Keycloak integration. Define account linking and revocation, role provisioning and source of truth. Backend application roles: `super_admin`, `support_manager`, `department_manager`, `department_employee`, `ai_reviewer`, `auditor`, `ml_engineer`, `integration_service`. Define explicit permission matrix. Department users only access permitted tickets, complaints and scoped evidence; access to full call recordings/transcripts requires distinct authority. Reviewer correction cannot overwrite original predictions; audit logs and metrics restricted. Integration service can ingest without admin access. ML engineer should use authorized synthetic or de-identified data. Apply restrictions in list queries, detail handlers and signed URLs, not just UI. Document policy for revocation and expired signed URLs.

## 7. Audio upload and transactional consistency

Generate `calls/YYYY/MM/DD/<call_uuid>/original/<audio_uuid>.<ext>`. Never trust user paths/MIME/extension; validate actual content via bounded probe and test genuine support. Compute SHA-256, size, duration, sample rate and channels. Stream/bound disk and memory, enforce proxy/app limits. Reject empty/corrupt/unsupported/oversized input. Use private storage, authorized retrieval with bounded expiry. External call ID and scoped idempotency key dedup business events; identical bytes alone do not identify a call.

Design durable upload lifecycle: reserve stable IDs/status, store object with integrity check, then commit finalized metadata + job + stage + outbox in one DB transaction. If DB commit fails after object write, reconcile abandoned objects/reservations without deleting active uploads. If object missing, fail/repair explicitly before enqueue. Return 202 only after required durable objects and DB commit. Fingerprint idempotency payload including audio checksum and relevant metadata; conflicting key returns 409. Concurrent identical requests must not create duplicates. Define in-progress/retry/expiry semantics and lease-safe cleanup.

## 8. Workflow state and queue topology

Job states: `RECEIVED`, `QUEUED`, `PROCESSING`, `NEEDS_REVIEW`, `COMPLETED`, `FAILED`, `CANCELLED`. Stage states: `PENDING`, `QUEUED`, `RUNNING`, `SUCCEEDED`, `RETRY_PENDING`, `FAILED`, `SKIPPED`, `CANCELLED`. Ticket states: `OPEN`, `ASSIGNED`, `IN_PROGRESS`, `WAITING_FOR_CUSTOMER`, `RESOLVED`, `CLOSED`, `REJECTED`. Planner must specify transition tables and invariants, including cancellation, human-review resolution, failure, retry and reprocess. Review is not a lost job; determine when processing vs business lifecycle is terminal.

| Queue/routing key | Stage | Consumer |
|---|---|---|
| audio.validation | AUDIO_VALIDATION | audio |
| audio.preprocessing | AUDIO_PREPROCESSING | audio |
| audio.diarization | SPEAKER_DIARIZATION | audio |
| audio.transcription | TRANSCRIPTION | audio |
| text.normalization | TRANSCRIPT_NORMALIZATION | text |
| text.classification | CLASSIFICATION | text |
| text.extraction | INFORMATION_EXTRACTION | text |
| text.summarization | SUMMARIZATION | text |
| results.aggregation | RESULT_AGGREGATION | routing |
| results.alignment | COMPLAINT_ALIGNMENT | routing |
| results.validation | RESULT_VALIDATION | routing |
| routing.execution | ROUTING | routing |
| tickets.creation | TICKET_CREATION | routing |
| notifications.delivery | synthetic notification intent only | routing or dedicated |
| dead_letter | failed/quarantined messages | maintenance/authorized inspection |

Explicit durable exchanges, bindings, persistent JSON task envelopes, acknowledgements, confirmations, unroutable detection and DLQ. Verify Celery task envelope and publisher confirms with actual versions; do not send arbitrary raw domain JSON to a Celery queue expecting a Celery message. Use stable IDs and validate the embedded event schema. Example logical envelope:

```json
{"event_id":"uuid","event_type":"transcription.requested","schema_version":1,"correlation_id":"uuid","causation_id":"uuid","call_id":"uuid","job_id":"uuid","stage_id":"uuid","attempt":1,"created_at":"2026-01-01T00:00:00Z","payload":{"audio_id":"uuid","storage_key":"calls/example.wav"}}
```

No raw audio, secrets or unrestricted transcripts in broker payloads. Queue backlog can delay work; bounded concurrency/prefetch/timeouts and admission control prevent resource exhaustion. Avoid broker queue overflow policies that silently drop committed work. Single-node dev broker is not HA; future quorum queues/replication require validation.

## 9. Transactional outbox and failure recovery

Each business transition requiring work commits state + next-stage record + outbox event together. Outbox publisher claims bounded batches safely (e.g. SKIP LOCKED plus leases), publishes with confirmation and checks unroutable results, then marks published. A crash between publish and mark causes duplicate delivery by design. Consumer uses atomic stage claims, lease/heartbeat and fencing token; stale workers cannot commit. Commit completed stage, immutable artifacts, processed-event marker/business effects and downstream outbox in appropriate transaction. Avoid permanently marking an event processed before effects complete. Distinguish duplicate in-progress from completed; recover stale claims. Do not hold long database transactions during external inference/storage operations. Specify retry owner to avoid duplicate Celery/application retry scheduling. Reconciliation recovers missing dispatch, stale jobs and failed publication; use bounded scans. Transient failures use exponential backoff+jitter; invalid/poison messages terminate or quarantine; retry exhaustion produces terminal failure and observable dead-letter record. Preserve successful prior stages. Use database constraints for effect deduplication; Redis locks alone insufficient. Document publisher/worker crash windows, graceful shutdown and manual replay safety. No exactly-once delivery claims.

## 10. Parallel mock pipeline and routing

See `part2-integration-guide.md` for contracts. After persisted transcript: classification and extraction scheduled independently; summarization may follow extraction, never feed classification. PostgreSQL join checks required branch artifacts, prevents premature or duplicate aggregation and handles reverse order, retry and failure. Persist aggregation/alignment/validation and downstream outbox atomically. Mock alignment deterministic and synthetic. Validate evidence belonging to the correct version, active departments, decision semantics and probabilities. No complaint → successful completion without ticket. Low confidence, unknown, insufficient info, discrepancy → review. Multiple complaints → separate tickets according to mock policy. One primary department, supporting assignments if justified. Preserve history on corrections and transitions. Use configurable uncalibrated mock thresholds. No real CRM or notifications.

## 11. Operational baseline

Structured logs with timestamp, level, service, request/correlation/call/job/stage/event IDs, error code, duration; redact tokens, credentials, raw audio and full transcripts. Prometheus request counts/latency/errors, jobs/stage duration/fail/retry, pending outbox/publication errors, tickets/reviews; no individual IDs as metric labels. Audit call registration/access, department/policy changes, ticket/review actions, retries/reprocessing and admin changes. Use internal access for detailed metrics/health. Cache TTL/invalidation, documented outage behavior. Safe CORS, TLS plan, private object storage, least privilege, secure proxy, retention and backup plan. No automatic customer deletion without approved retention policy. Test bounded upload resources, DB pools, queue lag, retry limits, small controlled load and recovery. Mock performance is not real AI capacity.
