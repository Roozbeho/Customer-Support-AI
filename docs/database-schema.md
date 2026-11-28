# PostgreSQL schema

The application database has four Alembic revisions. The initial SQLAlchemy table definitions are in `src/support_ai/persistence/schema_v1.py` and are frozen for the initial revisions. Add new Alembic revisions for schema changes. Run migrations through the dedicated owner role using `make migrate`. The application process has its own login role and pools.

| Revision | Tables |
|---|---|
| `0001_identity` | Users, roles, grants, ingest sources, departments, policy revisions and activation, customers, and audit |
| `0002_ingestion` | Calls, leased object attempts, logical recordings and physical object history, idempotency records, and a capacity lock row |
| `0003_workflow` | Processing jobs, stages, execution attempts, artifacts, outbox, processed events, transcripts, segments, and model predictions |
| `0004_ticketing` | Stable issues, complaint revisions and evidence, department assignments, tickets, reviews, and synthetic notification intents |

```mermaid
erDiagram
    INGEST_SOURCES ||--o{ CUSTOMERS : scopes
    INGEST_SOURCES ||--o{ CALLS : registers
    CUSTOMERS o|--o{ CALLS : appears_on
    CALLS ||--o{ UPLOAD_ATTEMPTS : owns
    CALLS ||--o| AUDIO_FILES : retains
    CALLS ||--o{ PROCESSING_JOBS : versions
    ROUTING_POLICIES ||--o{ PROCESSING_JOBS : pins
    PROCESSING_JOBS ||--o{ PROCESSING_STAGES : runs
    PROCESSING_STAGES ||--o{ OUTBOX_EVENTS : dispatches
    PROCESSING_STAGES ||--o{ PROCESSING_ARTIFACTS : produces
    PROCESSING_JOBS ||--o| TRANSCRIPTS : preserves
    TRANSCRIPTS ||--o{ TRANSCRIPT_SEGMENTS : locates
    PROCESSING_JOBS ||--o{ COMPLAINTS : extracts
    COMPLAINTS ||--o{ COMPLAINT_REVISIONS : tracks
    COMPLAINT_REVISIONS ||--o{ COMPLAINT_EVIDENCE : cites
    TRANSCRIPT_SEGMENTS ||--o{ COMPLAINT_EVIDENCE : grounds
    ISSUES o|--o{ COMPLAINTS : links
    ISSUES ||--o| TICKETS : identifies
    ISSUES ||--o{ DEPARTMENT_ASSIGNMENTS : routes
    PROCESSING_JOBS ||--o{ HUMAN_REVIEWS : opens
```

Public entity keys are UUIDs. Timestamps use PostgreSQL `timestamptz` and application connections set UTC. Composite foreign keys scope customers to sources, recordings and run lineage to calls, and evidence to its original transcript. Partial unique indexes enforce source-local external call IDs, one active job per call, and one current primary assignment per issue. The ticket sequence can have gaps. The application role has insert and read access to append-only outputs and history. Transactional rules requiring live department checks, compare-and-set transitions, and full segment-length validation also require application code in later milestones.

## Upgrade and recovery

```sh
make build up STACK=infra
make migrate
```

Migrations use an advisory transaction lock and PostgreSQL transactional DDL. `GET /health/ready` checks the schema head through the application role. The migrations' downgrade paths remove tables and their data. Exercise them only on a disposable, generated test project using the matching `SUPPORT_ALLOW_TEST_DOWNGRADE` identity. In a retained environment use a forward migration or a tested backup and restore procedure.
