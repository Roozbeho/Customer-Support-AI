# Execution and recovery

PostgreSQL owns stage state, leases, retries and effects. RabbitMQ carries versioned references and Celery acknowledges completed deliveries after execution. A worker verifies the canonical event and queue against PostgreSQL, claims the job and stage under row locks, and creates a bounded lease and attempt. A prefork child opens its own database pool and S3 reader. A heartbeat renews the current lease every ten seconds. The worker checks job state, the execution token, its dispatch generation and the lease deadline before committing an outcome.

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: claim and fence
    RUNNING --> SUCCEEDED: persist outcome and processed event
    RUNNING --> RETRY_PENDING: retryable outcome or expired lease
    RETRY_PENDING --> QUEUED: due and new dispatch generation
    RUNNING --> FAILED: terminal failure or exhausted attempts
    FAILED --> QUEUED: authorized retry with new epoch
    QUEUED --> CANCELLED: authorized cancellation
    RUNNING --> CANCELLED: authorized cancellation and fence
```

The stage limit is 30 seconds soft and 45 seconds hard. The watchdog retries expired executions and rearms confirmed events that stayed unclaimed for two minutes. It uses the same event ID when rearming an unclaimed generation and a new ID when scheduling a new execution generation. The default per-epoch attempt count is three. Manual retry advances the epoch and preserves successful artifacts. Cancellation fences incomplete work and keeps committed artifacts.

Delivery bodies rejected before a durable claim go through the private RabbitMQ quarantine. Worker logs record the rejection class. The watchdog resumes eligible work from PostgreSQL after recovery. To investigate a test failure, inspect the scoped job and stage rows, attempt history, outbox timestamps and structured logs for the job ID. Use bounded polling and the test project's Compose environment when running the live fault suite.

After bringing up the infrastructure and applying migrations and seed, use `make up STACK=pipeline` to start the three consumers, publisher and maintenance. The audio, text and routing workers start with one, two and one prefork processes respectively. The worker credentials grant work queue consumption. Quarantine read access stays with the separate operations identity.

For the live worker verification, use the isolated Compose procedure in [Deployment](deployment.md). Enable `SUPPORT_WORKER_TEST_FAULTS=true` in that project's Compose environment. On the host running the test, set `SUPPORT_M08_WORKERS=1` and `SUPPORT_M02_ALLOW_FAULTS=1`, then run `make test PYTEST_ARGS='-m m08'`. The harness starts and stops the three services it needs. It uses real time limits for the worker subprocess and advances a leased fixture's expiration in PostgreSQL for the watchdog recovery checks.
