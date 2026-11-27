# Architecture decision records (ADR)

**Status:** Initial user-selected decisions; pending technical validation in Planning Mode. Do not present these as implemented. The planner must confirm compatibility, document unresolved alternatives and obtain approval for material changes.

| ADR | Decision | Alternatives | Rationale / trade-offs |
|---|---|---|---|
| 001 | Modular monolith + independent workers | Microservices; traditional monolith | Shared business consistency and lower complexity; scale slow workers independently. Requires explicit boundaries. |
| 002 | FastAPI + Pydantic | Django/DRF; NestJS | Python AI ecosystem, typed contracts and API-first development. Admin/auth features need deliberate implementation. Async API does not make inference nonblocking; use workers. |
| 003 | PostgreSQL + SQLAlchemy + Alembic | MySQL; MongoDB | Strong relationships/transactions and JSONB for flexible metadata. Requires migration/index discipline. |
| 004 | MinIO S3-compatible object storage | DB binaries; filesystem; managed S3 | Separates large recordings from relational data; private object access and migration-friendly adapter. Cross-system consistency needs explicit reconciliation. Validate supported image/license. |
| 005 | RabbitMQ + Celery | Redis broker; Kafka; Temporal | Task routing and worker ecosystem appropriate for current jobs. At-least-once delivery; requires idempotency and durable orchestration. Confirm actual transport support for confirms/DLQ. |
| 006 | Redis non-authoritative | Memcached; no cache | Useful for caching and rate limiting. Correct business processing must not depend on cache survival. |
| 007 | Transactional outbox + DB-backed state | Direct publish; in-memory workflow | Avoids lost scheduling on partial DB/broker failure; may publish duplicates. Requires consumer dedup, fencing, reconciliation. |
| 008 | Keycloak/OIDC + application RBAC | Custom passwords; managed IdP | Avoid implementing password auth. Need issuer/audience/JWKS and explicit resource policy. Local role source must be unambiguous. |
| 009 | Parallel decision/extraction on original transcript | Sequential LLM summary → Mizan | Reduces summary-induced classification error; preserves evidence. Multi-complaint alignment remains a future challenge. |
| 010 | Mock AI now, providers later | Real models in Part 1 | CPU-only repeatable tests and stable contracts. Mock quality and latency do not prove real inference behavior. |
| 011 | Docker Compose + Nginx | Kubernetes; direct install | Reproducible initial development. Not HA; production scale later. |
| 012 | Stage-gated verification with real infra | Only mocked/eager tests | Detect integration and crash/concurrency bugs. Higher execution cost; isolate tests and record actual evidence. |
| 013 | Versioned immutable outputs | Overwrite model decisions | Reproducibility and human-correction audit. Requires lineage and reprocessing dedup policy. |
| 014 | No external side effects in mock mode | Real CRM notifications | Prevent synthetic data from entering company systems. Mock intents only. |
| 015 | Structured logs + basic Prometheus | Full observability platform immediately | Operational visibility without early overengineering. Tracing/dashboards later. |

## Required ADR format for planning and implementation

For each significant additional decision, append:

```text
ADR ID / title:
Status: Proposed / Approved / Superseded
Date:
Context and constraints:
Options considered:
Decision:
Rationale:
Consequences and risks:
Mitigation:
Affected contracts/files/milestones:
Verification method:
Approval (if required):
```

## Decisions the planner must explicitly resolve

- Compatible Python/dependency/container versions; MinIO distribution/licensing; PostgreSQL driver URLs and sync/async process boundaries.
- Upload reservation/finalization/reconciliation and idempotency fingerprint concurrency; recovery and safe cleanup grace periods.
- Celery-compatible event envelope, publisher confirms and mandatory routing; durable queue type; retry owner; late acknowledgements and crash recovery; invalid message quarantine.
- Stage claim, heartbeat, lease and fencing design; join transaction; dedup scope and retry versus reprocessing semantics.
- Immutable routing policy snapshots; historical department data; preventing duplicate tickets across reprocessing runs.
- Keycloak issuer/JWKS deployment, application role provisioning/revocation and permission matrix; mock-mode isolation.
- Liveness/readiness/degraded dependencies; rate-limit failure behavior; bounded resource defaults and safe test isolation.
- Migration/seed startup order, test commands, CI resource limits, and meaningful milestone gates.

Record unresolved choices and ask only blocking questions. Do not rewrite this file as though decisions were approved when approval has not occurred.
