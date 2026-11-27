# Prompt 01 — Planning Mode

Act as a senior software architect, backend engineer, distributed systems engineer, security engineer and QA lead. Read `AGENTS.md` and all files in `docs/`, especially `part1-specification.md`. The specification defines a Persian customer support call processing backend with mock AI for Part 1. The future Mizan decision pipeline and LLM extraction/summarization pipeline are independent and use original transcript evidence.

**Do not begin application implementation.** Inspect the existing repository and development environment read-only. Preserve existing files. Do not expose secrets, start or mutate services, install packages or perform destructive operations during planning. If Plan Mode prevents writing documents, return the proposed changes in your plan; otherwise update the planning documents only when permitted.

Create a comprehensive, executable implementation plan covering:

1. Repository/environment findings, tool and version compatibility, dependency/container pinning and resource limitations.
2. Final architecture, module boundaries, responsibility matrix and repository layout.
3. PostgreSQL schema, ERD, nullability, FK/unique/check constraints, indexes, history and migration strategy.
4. API contracts, status codes, errors, pagination, idempotency and role/resource permission matrix.
5. MinIO upload lifecycle, bounded validation, signed access, DB/storage consistency and reconciliation.
6. Keycloak/OIDC issuer/audience/JWKS, user provisioning/revocation and authorization.
7. RabbitMQ topology, Celery-compatible envelope, confirms, unroutable handling, acknowledgements and queue isolation.
8. Transactional outbox, consumer deduplication, stage leases/fencing, retry owner, dead-letter handling, crash windows and recovery algorithms.
9. State transition tables for jobs/stages/tickets/reviews; retry versus reprocessing and historical ticket semantics.
10. AI provider input/output contracts, original transcript independence, durable parallel branch scheduling and join, mock alignment and validation.
11. Security/privacy, development-vs-production safeguards, safe test isolation and operational metrics.
12. Milestone-by-milestone tasks, dependencies, exact test commands and acceptance criteria; cover all E01–E15 scenarios in `docs/test-plan.md`.
13. Risks, contradictions, overengineering, technical incompatibilities and mitigation options. Do not blindly accept the specification if a real issue is discovered.
14. Blocking questions versus non-blocking assumptions and required user inputs. Use configurable safe defaults for the latter. Do not invent real policies or credentials.
15. Part 2/3 compatibility and explicit out-of-scope features.

For each milestone specify objective, concrete files/interfaces, dependencies, implementation approach, tests, pass/fail criteria, recovery risks and evidence to record. Review existing decisions in `docs/architecture-decisions.md`; propose material deviations with alternatives, consequences and explicit approval requirements. Reconcile contradictory requirements instead of silently weakening them. Establish a clear ordering for infrastructure boot, migrations, auth and worker tests. Plan small, independently verifiable increments.

Produce a revised `docs/implementation-plan.md`, architecture/ADR/test-plan refinements and user-input register. If files cannot be edited in planning mode, return complete proposed content or patches for later persistence. Include a summary of blocking issues and recommended decisions. Present the plan for review. **Wait for user approval before implementation.**
