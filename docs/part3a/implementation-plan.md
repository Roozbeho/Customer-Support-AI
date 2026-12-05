# Part 3A · Persian RTL Support Workspace

**APPROVED — READY FOR IMPLEMENTATION**

Approved December 2, 2026. Apply all accepted R01–R11 corrections in the [independent review](architecture-review.md).

### Summary

Build a Persian RTL operations workspace for support managers, assigned AI reviewers, department staff, and authorized administrators. Use a React, TypeScript, Vite, and Ant Design SPA served through the existing Nginx edge. Reuse Keycloak, FastAPI, PostgreSQL, SeaweedFS, RabbitMQ, Celery, Redis, and the existing mock pipeline. Support the full flow from authorized upload through processing, original evidence, human review, and ticket resolution. Ship basic analytics backed by scoped PostgreSQL aggregates.

Keep Part 3A focused on the required workflows. Reserve dark mode, batch upload, export, waveform, and richer dashboards for later prioritization. Part 3B owns real notifications, SLA policy, CRM, and telephony. Part 3C owns production rollout, capacity, and disaster recovery. Preserve Part 2 provider bindings, original artifacts, routing policy, and model execution.

### Milestones and exit criteria

| Stage | Implementation | Exit evidence |
|---|---|---|
| 0 · Baseline and approval | Save this draft. Independently review scope, API additions, privacy, acquisition sizing, and evidence reuse. Incorporate findings, obtain explicit approval, then use a dedicated `feature/part3a-frontend` branch from the approved documentation commit on baseline `9f39f00`. | Approved plan and API matrix. Branch, candidate, and acquisition ledger recorded. |
| 1 · Foundation | Create `frontend/` with `src/{app,routes,auth,api,features,components,styles,i18n,test}` and `e2e/`. Commit an npm lockfile, strict TypeScript configuration, RTL theme, accessible shell, and frontend quality scripts. Mount the host-built `frontend/dist` into the existing edge using `compose.frontend.yaml`. | Locked build, type, lint, formatting, and browser shell checks. Deep links and service routes pass through the edge correctly. |
| 2 · Identity and contracts | Extend the existing public `support-browser` client with exact SPA entries. Wire real login, identity bootstrap, route permissions, session renewal, and logout. Generate TypeScript contracts from FastAPI. | Real authorization-code exchange and logout, renewal with a short-lived synthetic realm token, protected reload, denial on unenrolled or disabled identity, and schema drift check. |
| 3 · Calls and overview | Extend the existing scoped call list with the fields and filters below. Add the scoped dashboard and analytics projection. Build the dashboard and calls list with server pagination and meaningful empty and error states. | Live scope, sorting, cursor, date-boundary, and count tests. Verify dashboard drill-down against matching API filters. |
| 4 · Upload and tracker | Reuse multipart registration, job and stage queries, and job commands. Add the dedicated owner-scoped registration status lookup. | Playwright upload through Nginx to actual storage, durable `202`, reload while queued, actual worker progression, validation and ambiguous-retry coverage. |
| 5 · Call and complaint detail | Add authorized browser media sessions and minimal typed read projections. Build run selection, stage history, original transcript, evidence navigation, model results, complaint revision comparison, and related work. | Browser playback and seek on stored audio with `206`. API negatives, original-versus-reviewed provenance, reprocessed, partial, multi-complaint, and zero-complaint cases. |
| 6 · Review | Reuse assignment and disposition commands. Add scoped workspace data, eligible reviewer choices, and actor-bound receipts. Enforce R03 under existing command locks. Build evidence selection, reason capture, receipt, and conflict recovery. | An assigned reviewer resolves a real mock-pipeline review. Manager verifies the persisted result and exactly one ticket. Test concurrent reviewers, correction, guardrails, and rejected proposals. |
| 7 · Tickets and department | Add scoped queue filters and workspace data. Reuse assignment, transfer, priority, and transition commands and ticket history. | Primary manager assigns, employee transitions and resolves, manager verifies history and durable state. Supporting and unrelated department cases exercise distinct permissions. |
| 8 · Admin and analytics | Use existing departments, users, routing policies, and audit APIs. Finish scoped analytics, date filters, definitions, and keyboard-accessible data alternatives. | Manager, administrator, auditor, and non-administrator paths tested against actual APIs. |
| 9 · Browser and review candidate | Run integrated browser scenarios, inspect rendered views, fix usability and accessibility findings, and complete local operator docs. | Candidate identified by commit and diff. Sanitized screenshots, visual findings and fixes, browser outcomes, and known limitations recorded. |
| 10 · Independent code review and final verification | Independent reviewer inspects the actual candidate and tests. Fix findings, then run the full applicable offline regression and browser suite on the final candidate. | A01–A14 recorded with commands, counts, exit status, coverage, scope, and evidence. Final tag follows user acceptance. |

After each implementation stage, run the focused changed-path tests and update `08-progress-and-handoff.md`. Expand immediately when a change touches shared authorization, API shape, schema, security, or worker behavior. Run the full suite after independent review and fixes, and repeat affected gates if the final candidate changes.

### Implementation and rollout

- Use feature-local components and query keys. Use TanStack Query for server state, a single authenticated Fetch client, and an XHR transport inside the same API module for upload byte progress. Use Ant Design Form for forms and Zod for untrusted dynamic response projections. Use route-level lazy loading and modular ECharts imports. Keep authentication, filters, and media state out of persistent application stores.
- Use `frontend/package-lock.json` as the dependency authority. Add `api:generate` and `api:check` scripts that call `create_app(Settings(_env_file=None)).openapi()` from the locked Python environment without starting the app lifespan. Generate `src/api/generated.ts` with `openapi-typescript`, format it deterministically, and compare regenerated bytes in CI. Describe the actual multipart, bearer, errors, and media responses where OpenAPI currently underspecifies them. Use typed allowlisted projections for UI-facing JSON artifacts. Preserve existing wire fields and defaults.
- Add a `--frontend-e2e` selection to `scripts/isolated_gate.py` using its isolated project configuration, migration, seed, health, profile, and teardown helpers. Serve the built SPA, start real pipeline services in mock mode, and provision synthetic least-privilege users through existing OIDC and application enrollment. Use Playwright browser contexts per role. Exercise access through the edge and corroborate durable outcomes through authorized API reads or the existing test-only PostgreSQL helper. Test-only fixture controls stay inside the isolated harness.
- Serve static files and Vite watch builds on the same origin as the API and Keycloak. Keep `/api/`, `/health/`, `/openapi.json`, the docs paths, and Keycloak paths reserved so unmatched service requests retain their own errors. Cache hashed assets, give HTML and auth-sensitive content `no-store`, preserve request IDs and range headers, and retain the current upload limit and buffering rules. Use same-origin CSP with scripts restricted to self, Ant Design-compatible inline styles, local media previews using `blob:`, and no embedding of the SPA. Test headers and actual OIDC redirects. Document loopback setup, existing realm import behavior, env values, seeded accounts, and start/build/stop commands.
- Use the existing PostgreSQL schema. The planned reads, filters, media sessions, and commands need no migration or backfill. Test aggregate and list query plans with representative synthetic data. A demonstrated index need goes back through plan review before any migration. Roll back by removing the frontend Compose overlay and SPA-specific redirect and origin configuration and deploying the prior API/edge. Existing call, ticket, and review data remain readable through the original contracts.

Use one edge template. Fingerprint the build assets, lock, frontend sources and overlay. Keep internal service routes private and keep reserved paths out of SPA fallback. Use `127.0.0.1` consistently for the local issuer and origin. Retain all P0 requirements and existing live infrastructure, accessibility and performance gates.

### Verification commands

The frontend scripts and `--frontend-e2e` option below are implementation deliverables. The existing backend commands already exist. Run these after the reviewed acquisition preflight, with all required assets local.

```bash
npm --prefix frontend run typecheck
npm --prefix frontend run lint
npm --prefix frontend run format:check
npm --prefix frontend run api:check
npm --prefix frontend run test:coverage
npm --prefix frontend run build

export SUPPORT_LIBRARY_REGISTRY=public.ecr.aws/docker/library
export SUPPORT_KEYCLOAK_IMAGE=support-m02-keycloak:26.8.2-75b5c435a83b
export UV_OFFLINE=1 UV_NO_SYNC=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1

make verify COMPOSE=docker-compose VERIFY_ARGS=--offline-build
.venv/bin/python scripts/isolated_gate.py \
  --compose docker-compose --offline-build --frontend-e2e
git diff --check
```

Use `vitest run --coverage` for frontend coverage with **85% lines and 75% branches** across application modules. Generated types and test infrastructure are excluded. Explicitly cover auth refresh and denial, upload reconciliation, scope changes, Unicode evidence offsets, date boundaries, media expiry, and mutation conflicts. Existing backend `make verify` thresholds remain 85% overall lines and 90% lines for the existing critical groups, with branches reported. Preserve backend CI gates and run Part 3A quality and browser commands on a preprovisioned runner without the cold-runner acquisition override. Record hosted execution separately from local verification.

### A01–A14 acceptance

| Gate | Required final evidence |
|---|---|
| A01 | Verified baseline, reviewed and approved plan, actual contract and role map, supplied files preserved. |
| A02 | Clean locked frontend build and reproducible local edge deployment, dependency/browser inventory and acquisition ledger. |
| A03 | Real Keycloak login, renewal, logout, deep-link restore and role navigation. Direct unauthorized API calls denied. Inspect storage and network for credential leakage. |
| A04 | Scoped dashboard counts reconcile to seeded PostgreSQL data and matching drill-downs. Stable cursor paging, filters, and empty/loading/error tests. |
| A05 | Browser uploads synthetic audio through Nginx to SeaweedFS. Byte progress, durable acceptance, same-key retry, ambiguous disconnect reconciliation, and actual job state. |
| A06 | Stored recording plays and seeks through protected ranges. Correct transcript/evidence version, runnable multi/zero complaint cases, and unauthorized media/child requests denied. |
| A07 | Correct call-level and complaint-alignment results with raw scores and persisted provenance. Original values survive correction. Missing, ambiguous, and failed results are intelligible. |
| A08 | Assigned reviewer sees only assigned open work. Approve, correct, or reject as supported. Concurrent actions and duplicate submit produce one permitted effect with persisted review and ticket outcome. |
| A09 | Department-scoped queues and history, eligible assignee selection, allowed status transitions, transfer and priority permissions, and direct cross-department denials. |
| A10 | Real departments, approved user/policy/audit views and scoped analytics. Direct administrative and aggregate access negatives. |
| A11 | Actual visual inspection at 1440×900 and 390×844, with tablet/laptop layout spot checks, RTL, keyboard, contrast, responsive tables/dialogs, and accessibility results. |
| A12 | Full offline backend regression with live services, frontend unit/component and contract tests, authenticated browser E2E, and quality/coverage gates. Record skips or blocked commands explicitly. |
| A13 | Zero new paid calls and model downloads. Privacy and scope verified. Attach still-valid real AI evidence with a candidate impact check. |
| A14 | Independent review, fixes, exact final-candidate evidence, local runbook, known limitations, Part 3B handoff, and explicit user acceptance before tagging. |

## Approved call summary follow-up

The December 3, 2026 follow-up restores the end-to-end GapGPT summary for the approved synthetic fixture. GapGPT and classification read the committed transcript independently. A versioned, evidence-grounded call summary shares the reserved GapGPT response with complaint extraction. Expose it and its availability through the selected-run predictions endpoint, then render the summary in the Persian call detail. Keep legacy runs and the customer export restriction. Verify the share and the browser upload using the existing isolated live launcher, and run offline backend and frontend regression gates.

## Approved GapGPT summaries for all uploads

On December 5, 2026 the user requested automatic summarization for every uploaded recording, removed the cumulative paid-request budget cap, and confirmed company authorization to send full customer transcript text without redaction or reduction. This changes the approved Part 2 export policy for the operational path. The user confirmed the retention review and directed implementation. The application preserves existing local retention behavior. Provider retention is governed by the company-approved terms and has no separate application-enforced duration.

- Start summarization automatically after local transcription for each upload with usable speech. Keep GapGPT on the text worker and GPU classification on the routing worker. The two branches share the committed transcript and can run concurrently. Keep summary display independent of classification and routing completion.
- Send GapGPT the full text of every original transcript segment, including information spoken in the call, with opaque segment IDs. Keep recordings, separately stored customer fields, internal IDs, and credentials local. Use a distinct server-controlled operational policy binding. Keep the approved synthetic fixture path separate. Preserve local evidence offsets and validate returned quotes against the original transcript.
- Preserve bounded request sizes by splitting long transcripts into ordered windows with complete source coverage. Reuse completed windows on redelivery. Make incomplete coverage visible if a stage exceeds supported bounds. Agree on local and provider retention and deletion terms before enabling the operational binding.
- Reuse the audited PostgreSQL request reservation, stage fence, bounded HTTP settings, and single retry owner. Log sanitized usage and outcomes without a cumulative quota. Reuse the validated response for extraction and summary and preserve prior runs. Show no speech, pending work, and provider or policy failures explicitly in the existing Persian display.
- Verify full text and exact segment coverage in outbound payloads with synthetic data. Test that only the approved operational binding enables this payload, that logs omit transcript content, and that bounded windows preserve source offsets. Prove duplicate-safe processing and independence under a delayed GPU classification stage, and run browser upload through a persistent visible summary after reload. Complete applicable regression gates. Record live evidence separately from offline checks.
