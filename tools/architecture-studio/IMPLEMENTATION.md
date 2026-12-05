# Implementation plan

1. Index the source tree from Git, including nonignored worktree changes. Use Python and TypeScript ASTs to resolve calls, imports, JSX, FastAPI declarations and source ranges. Read the project's offline OpenAPI factory and SQLAlchemy metadata for contract and schema details. Validate against the four Alembic revisions. Parse Compose, Nginx, manifests and CI structurally, and exclude secret material from serialized values.
2. Publish normalized graph JSON and bounded snapshots atomically. Use file fingerprints to skip unchanged extraction and reuse unchanged AST results. Separate verified declarations, inferred relationships and unresolved dispatch.
3. Build a localhost-only Vite studio with scoped React Flow views and ELK in a worker. Keep workspace edits and proposed versions separate from extracted facts. Add path and impact traversal, health evidence, historical comparison and diagram/data exports.
4. Test extractor and worktree changes, graph operations, local persistence, schema fidelity and an actual browser session. Keep all studio code and outputs isolated from the application.

## Repository survey

| Area               | Evidence used for implementation                                                                                                                                                                         |
| ------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| API and middleware | `src/support_ai/api.py` registers router modules, OIDC state, body limits and exception handlers.                                                                                                        |
| Frontend           | `frontend/src/app/App.tsx` contains lazy React Router routes. `frontend/src/auth/` implements Keycloak session and access guards. `frontend/src/api/` contains the typed fetch layer and TanStack Query. |
| Persistence        | `src/support_ai/persistence/schema_v1.py` declares PostgreSQL Core tables. `migrations/versions/0001_identity.py` through `0004_ticketing.py` group DDL and grants.                                      |
| Processing         | `registration.py`, `publisher.py`, `worker.py`, `workflow.py`, `pipeline.py`, `real_pipeline.py` and `local_ml/` implement durable ingestion and processing.                                             |
| Deployment         | `compose*.yaml`, `Dockerfile`, `deploy/`, `frontend/vite.config.ts` and GitHub workflows describe services, overlays, ingress and checks.                                                                |
| Verification       | `tests/`, frontend colocated tests, `frontend/e2e/`, and `scripts/` contain contract, security, regression and live infrastructure checks.                                                               |

## Verification on December 5, 2026

The current worktree was indexed against Git HEAD `0fae338`, including existing uncommitted production changes. The model contains 2,636 entities and 5,888 relationships from 197 files, including 96 Python ASTs and 79 TypeScript and JavaScript ASTs. It includes all 67 operations from offline OpenAPI, two additional AST-discovered routes excluded from OpenAPI, 36 PostgreSQL tables, and 10 workflows. Validation returned zero errors. The model records 67 findings and 27 unresolved relationships, comprising 14 computed HTTP targets, two unmatched frontend API paths, and 11 dynamic dispatch sites.

| Gate                                                | Result                                                                                                                                                                                              |
| --------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `architecture:generate` and `architecture:validate` | Fresh snapshot on disk. Zero integrity errors and source references in range.                                                                                                                       |
| `npm test`                                          | 11 passed. Coverage includes stable identifiers, imports, HTTP consumers, all declared foreign-key column pairs, snapshot comparison, and live add/remove regeneration in an isolated Git checkout. |
| `npm run test:browser`                              | Seven Chromium tests passed against actual extracted data. Verified drill-down, schema handles, filters, proposal isolation, persistence, refresh, workflows, exports, and smaller viewports.       |
| Visual browser review                               | Checked context and a table drill-down at 1440 × 900, and context at 390 × 844. Final mobile rendering fit the document width.                                                                      |
| `architecture:build`                                | TypeScript and Vite production build passed. Vite emitted an upstream React Flow module-directive warning.                                                                                          |
| Existing backend offline regression                 | 184 passed across unit, API, contract and security tests.                                                                                                                                           |
| Existing frontend regression                        | 143 passed across 25 files with two Vitest workers. The initial run alongside the other verification suites hit six timing-sensitive failures.                                                      |
| Remaining explorer smoke checks                     | Backend, Frontend, Security, Infrastructure, and historical comparison rendered against the final snapshot with zero browser exceptions.                                                            |
| Studio formatting                                   | Ruff passed for the extractor, and Prettier passed for the TypeScript, JavaScript, CSS, and studio documents.                                                                                       |

One benchmark on the final model measured 4.75 seconds for cold extraction and 437 milliseconds for warm extraction and graph reconstruction, with zero files reparsed. The browser search-index algorithm took 7.57 milliseconds in the Node benchmark, and 320 searches averaged 0.36 milliseconds per query. These are local measurements, and browser paint time depends on the selected subgraph and device.

The new application, fixtures, and verification tools live under `tools/architecture-studio/`. The sole edited existing file is `AGENTS.md`, which records the architecture maintenance policy. The studio used the existing Python environment and installed Chromium. The implementation and validation did not use production services, customer recordings, model downloads, or the paid inference API.
