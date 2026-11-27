# Customer Support AI — Part 1 coding-agent specification pack

This is a **planning and implementation instruction pack**, not a working application. All architecture and milestones are initial proposals, pending review and approval; no application code, tests or infrastructure have been implemented or executed by creating this pack.

## How to use

Extract the archive into your project repository root so that `AGENTS.md`, `docs/` and `prompts/` are visible to your coding agent. If the repository already contains these files, merge them carefully rather than overwriting your work. This README is a pack guide; the implementation agent must later create/update the actual application README while preserving these instructions as appropriate.

1. Open Plan Mode. Tell the agent to read `AGENTS.md` and all `docs/` files, and execute `prompts/01-planning.md`. Do not implement yet.
2. Review the resulting plan. Prefer a separate reasoning agent for `prompts/02-architecture-review.md`; give it the actual proposed plan and files. Resolve blocking questions and approve the revised plan explicitly. If Plan Mode did not persist files, instruct the implementation agent to persist the approved plan before coding.
3. Exit Plan Mode and use `prompts/03-implementation.md` only after approval. Let the agent execute milestone-by-milestone in the repository with terminal access; approve necessary tool permissions as appropriate.
4. Ask an independent agent to run `prompts/04-independent-code-review.md` against the actual implementation. Save its findings in the repository or pass them to the next agent.
5. Use `prompts/05-fix-and-final-verification.md` to resolve findings and rerun gates. Start Part 2 only after satisfactory acceptance.

### Minimal first message to the planner

> Read AGENTS.md and every Markdown file in docs/. Follow prompts/01-planning.md. Inspect the repository and environment and produce the complete implementation plan. Do not implement application code yet. Wait for my approval.

## File guide

| File | Role |
|---|---|
| AGENTS.md | Persistent agent rules and execution modes |
| docs/part1-specification.md | Master requirements and scope |
| docs/architecture.md | Proposed architecture, schema, APIs, queues and reliability design |
| docs/architecture-decisions.md | Initial technology decisions and ADR format |
| docs/implementation-plan.md | Draft 15-stage roadmap and gate template; planner revises |
| docs/test-plan.md | Detailed tests and 15 mandatory acceptance scenarios |
| docs/user-inputs-required.md | Missing business inputs and safe development assumptions |
| docs/part2-integration-guide.md | Future AI provider contracts and independent branches |
| docs/implementation-progress.md | Initially empty evidence log; agent completes during work |
| docs/final-verification-report.md | Initially unexecuted report; agent fills with measured results |
| prompts/01-planning.md | First Plan Mode instruction |
| prompts/02-architecture-review.md | Independent plan critique |
| prompts/03-implementation.md | Execute approved milestones |
| prompts/04-independent-code-review.md | Independent code and test audit |
| prompts/05-fix-and-final-verification.md | Fix findings and final acceptance |

Keep this pack in the repository across sessions. The agent should use the on-disk approved plan, actual code and verification records rather than relying on chat memory. Never put real credentials or customer recordings in these Markdown files. No GPU is required for Part 1. Real AI performance, production capacity and operational policies remain to be established in later phases.
