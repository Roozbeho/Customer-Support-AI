# Prompt 02 — Independent Architecture Review

Act as an independent senior software architect, reliability engineer and security reviewer. Read `AGENTS.md`, `docs/part1-specification.md`, the proposed `docs/implementation-plan.md`, `docs/architecture.md`, `docs/architecture-decisions.md`, `docs/test-plan.md`, `docs/part2-integration-guide.md` and `docs/user-inputs-required.md`. Inspect the repository if useful. Review the actual proposed plan, not just the initial baseline. If no proposed plan has been supplied, flag that as a blocker to reviewing it.

Do not implement application code or automatically approve prior decisions. Critically assess:

- Scope, overengineering, missing features and dependency/runtime compatibility.
- Database consistency, schema constraints, indexes, migration order, history and reprocessing deduplication.
- Cross-system upload failures, idempotency races, object cleanup and signed URL access.
- Celery/RabbitMQ message protocol, publisher confirms, durable outbox, duplicate delivery, retry ownership, stale claims/fencing, worker/publisher crashes, DLQ/replay.
- Parallel branch orchestration, premature/duplicate joins, evidence validation and independence of Mizan from generated summaries.
- JWT/OIDC trust boundaries, RBAC/BOLA, department isolation, secrets, mock-mode safety and privacy.
- Resource bounds, queue overload, health/readiness, service recovery and scaling.
- Test isolation, realistic integration tests, concurrency/fault scenarios and measurable milestone gates.
- Maintainability, documentation, user inputs, and Part 2/3 integration risks.

For each finding give ID, severity (critical/high/medium/low), requirement/plan section, concrete failure scenario, impact, recommended solution and test to prove it. Distinguish confirmed design defects from risks requiring verification. Prioritize critical/high findings and do not suggest unnecessary infrastructure.

Produce a revised plan and ADR changes addressing the findings; record remaining trade-offs and blocking user decisions. Persist or return proposed document changes depending on tool permissions. **Do not begin implementation until the revised plan is explicitly approved by the user.**
