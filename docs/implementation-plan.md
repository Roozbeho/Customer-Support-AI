# Part 1 implementation plan — initial milestone proposal

**Status:** DRAFT / NOT APPROVED. Planning agent: expand and revise based on actual repository inspection. Implementation agent: start only after user approval. This file is a proposed roadmap, not evidence of work completed.

## Planning deliverables

Inspect repository, current git state, environment/tools, Python/Docker/Compose versions, permissions, port conflicts, existing services, dependencies and tests. Do not expose secrets. Specify exact compatible versions, packaging, module ownership, schema/constraints/indexes, API contracts, RBAC matrix, queue topology, message envelope, upload/outbox/retry/lease algorithms, state machines, durable branch join, test isolation and startup. Review contradictions and risks. Define per-milestone files, dependencies, acceptance criteria and commands. Record blocking and non-blocking unknowns. No application code in planning mode.

## Milestones and gates

| Stage | Scope | Prerequisite | Mandatory gate / evidence |
|---|---|---|---|
| 0 | Repository and environment inspection; architecture, ADR, test plan, risk and input review | User-authorized planning | Approved plan; environment findings and blockers recorded |
| 1 | Project packaging, uv lock, settings, logging, FastAPI baseline, Ruff/mypy, pytest | 0 | Config validation, safe env isolation, initial app smoke and quality checks |
| 2 | Docker/Compose, Nginx, Postgres, MinIO init, Redis, RabbitMQ, Keycloak, health checks | 1 | Actual image builds and service readiness/connectivity; no unexplained manual setup |
| 3 | SQLAlchemy models, constraints, repositories, session handling, Alembic, seed data | 2 | Real PostgreSQL migrations, rollback/relationships/constraints/versioning tests |
| 4 | Keycloak/OIDC JWT validation, roles/membership, resource-level RBAC | 3 | JWT unit + real Keycloak auth, role matrix and isolation tests |
| 5 | Customer/department APIs, policy versioning and seed | 4 | API, uniqueness, Persian text, inactive department and history tests |
| 6 | Object storage, secure upload/access, lifecycle and idempotency | 5 | Real MinIO + API tests; upload failure and concurrency tests. Registration not exposed as accepted until Stage 7 commits job/outbox. |
| 7 | Jobs/stages, state transitions, RabbitMQ topology, outbox publisher, durable dedup | 6 | Durable registration + dispatch, actual broker confirms, duplicate/crash/recovery tests |
| 8 | Celery worker queues, retries, leases, DLQ, reconciliation | 7 | Actual worker execution, retry/timeout/crash/recovery and no duplicate effects |
| 9 | Typed mock AI providers, contracts, scenario fixtures, provenance | 3,8 | Contract validation, deterministic mocks, branch independence tests |
| 10 | Persisted mock transcription, independent branches, join/alignment/validation | 8,9 | Real async branch race and retry tests; aggregation once, valid artifacts |
| 11 | Complaints/evidence, routing, tickets, reviews, status history and endpoints | 10,4 | Zero/one/many complaints, low-confidence review, ticket dedup, RBAC and historical provenance |
| 12 | Audit/log/metrics and foundational security verification | 1–11 | Correlation propagation, redaction, audit, metrics, security suite |
| 13 | E2E, resilience, concurrent bursts and clean install | 12 | All 15 acceptance scenarios in test plan executed against real infra; fix regressions |
| 14 | Final QA, documentation, CI and Part 2 handoff | 13 | Full verify, coverage, image build, clean startup, actual report, independent review/fixes |

## Mandatory implementation loop

For each stage: inspect current state → define testable acceptance criteria → write tests → implement → run focused tests → inspect logs/failures → fix → rerun focused and relevant regression tests → record commands/results in `implementation-progress.md` → verify gate. Never skip mandatory failures to advance. When environment blocks a test, mark it unverified and continue only independent work. Use bounded timeouts and isolated infrastructure. No destructive command against user data. Do not claim absence of bugs.

## Milestone expansion template (planner fills before implementation)

```text
Stage number/title:
Objective and scope:
Dependencies:
Files and interfaces:
Detailed implementation tasks:
Architecture decisions / open questions:
Failure and concurrency cases:
Test cases and fixtures:
Exact commands to run:
Acceptance criteria:
Evidence to record:
Risks and rollback/recovery:
Status: Planned / Approved / Implementing / Verified / Blocked
```

## Approval and change control

Planner must identify necessary deviations from master spec; reviewer must independently critique them. Record final decisions and present plan to user. After approval, small in-scope choices can proceed with documentation. Material architecture changes, real credentials or destructive operations require approval. Do not treat initial defaults as real company policy.

Approval status: **Pending**.
Approved plan revision: **Not assigned**.
