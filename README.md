# Customer Support AI — Part 1 specification and reviewed plan

The independent architecture review and revised plan are saved in this repository. **The revised plan awaits explicit approval.** Application code, application tests and live infrastructure verification are pending.

## How to use

Extract the archive into your project repository root so that `AGENTS.md`, `docs/` and `prompts/` are visible to your coding agent. If the repository already contains these files, merge them carefully rather than overwriting your work. This README is a pack guide; the implementation agent must later create/update the actual application README while preserving these instructions as appropriate.

1. Read `AGENTS.md`, the original specification, the architecture review and the revised plan. The earlier planner's proposal is retained for traceability.
2. Resolve the blocking inputs and explicitly approve the saved revised plan before application implementation. The storage substitution is conditionally authorized. Establish live compatibility with the isolated SeaweedFS suite at M2.
3. After approval, follow `prompts/03-implementation.md` milestone by milestone. Use an authorized Docker-enabled environment for the live gates and record measured results.
4. Run `prompts/04-independent-code-review.md` against the actual implementation and preserve the findings.
5. Use `prompts/05-fix-and-final-verification.md` to resolve findings and rerun gates. Start Part 2 after Part 1 acceptance.

The planned backend uses PostgreSQL, private S3-compatible SeaweedFS storage via boto3, RabbitMQ, prefork Celery, Redis, Keycloak and Nginx. Its mock Mizan and LLM extraction branches independently consume the committed original transcript. Single-node development uses only synthetic data. The [input register](docs/user-inputs-required.md) tracks the runner and deferred company inputs.

## File guide

| File | Role |
|---|---|
| AGENTS.md | Persistent agent rules and execution modes |
| docs/part1-specification.md | Original requirements and scope, with the conditional storage substitution recorded separately in ADR 004 |
| docs/planning-output.md | Historical original proposal |
| docs/architecture-review.md | Independent findings, SeaweedFS evidence and residual risks |
| docs/architecture.md | Revised architecture, schema, APIs, authorization and reliability design |
| docs/architecture-decisions.md | Revised decisions, trade-offs and verification conditions |
| docs/implementation-plan.md | Revised 15-milestone roadmap and gates, pending explicit approval |
| docs/test-plan.md | Mandatory component, real-infrastructure and resilience tests and E01–E15 |
| docs/user-inputs-required.md | Approval, runner, qualification and deferred business inputs |
| docs/part2-integration-guide.md | Future AI provider contracts and independent branches |
| docs/implementation-progress.md | Initially empty evidence log; agent completes during work |
| docs/final-verification-report.md | Initially unexecuted report; agent fills with measured results |
| prompts/01-planning.md | First Plan Mode instruction |
| prompts/02-architecture-review.md | Independent plan critique |
| prompts/03-implementation.md | Execute approved milestones |
| prompts/04-independent-code-review.md | Independent code and test audit |
| prompts/05-fix-and-final-verification.md | Fix findings and final acceptance |

Keep this pack in the repository across sessions. The agent should use the on-disk approved plan, actual code and verification records rather than relying on chat memory. Never put real credentials or customer recordings in these Markdown files. No GPU is required for Part 1. Real AI performance, production capacity and operational policies remain to be established in later phases.
