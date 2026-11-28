# RabbitMQ and the transactional outbox

RabbitMQ carries Celery protocol v2 JSON envelopes. The body contains event, call, job and stage IDs, dispatch generation and correlation references. PostgreSQL retains the authoritative input, scheduling state and outcome. Broker confirmations record a routed transport delivery. A worker effect requires its own durable state transition.

| Queue | Routing key | Intended stage family |
|---|---|---|
| `support.q.audio` | `audio` | Original validation and transcription |
| `support.q.text` | `text` | Classification, extraction and summarization |
| `support.q.routing` | `routing` | Routing and ticket effects |
| `support.q.quarantine` | `quarantine` | Restricted dead letters |

The three work queues bind to `support.jobs`. The quarantine queue binds to `support.quarantine`. Startup applies the quorum queue limits and at-least-once dead-letter configuration. The topology init verifies bindings and creates a separate publisher login scoped to writing the work exchange. Only private services can reach the broker and management listener.

```mermaid
sequenceDiagram
    participant API as FastAPI
    participant S3 as SeaweedFS
    participant DB as PostgreSQL
    participant P as Publisher
    participant B as RabbitMQ
    API->>DB: Reserve immutable attempt and replay binding
    API->>S3: Conditional PUT and full digest readback
    API->>DB: Finalize audio, job, first stage and outbox in one transaction
    DB-->>API: Durable commit
    API-->>API: Return 202 with status Location
    P->>DB: Claim one due event with a fenced lease
    P->>B: Mandatory persistent publication
    B-->>P: Confirm or return/NACK
    P->>DB: Record confirm or backoff only under the current token
```

Publisher claims use `FOR UPDATE SKIP LOCKED`. Network publication occurs after the claim commits. A returned or NACKed delivery remains eligible for retry with backoff. If the publisher dies after the broker confirms and before PostgreSQL records the confirmation, the lease expires and the next publisher uses the same event ID.

For a synthetic development project, first build the application image, start the infra stack, then run migrations and seed. Start only the publisher with `docker compose up -d publisher`, using the corresponding standalone Compose command where applicable. The publisher waits for topology initialization. Live worker execution, quarantine recovery, and reconciliation of confirmed work that was never claimed belong to later milestones.
