# 06 — Milestones, tests and verification

Planner adapts ordering to real dependencies but preserves gates. Do not start implementation before approved reviewed plan. Each milestone has focused tests, actual evidence, updated progress. Work in vertical slices to avoid building disconnected UI.

| Stage | Work | Exit evidence |
|---|---|---|
| 0 | Verify Part 2 baseline, actual contracts/roles/status/infra, dependency/cache sizes, UI plan, reuse map | Targeted baseline, approved API/UX and test plan |
| 1 | Setup frontend, pinned package manager/lockfile, routing/design tokens/RTL, shared states, existing deployment integration | Build/type/lint, shell visible, responsive route test |
| 2 | Real OIDC/Keycloak, API client/types, permission map, session/caches | Real auth and negative scope tests, route guards, refresh/logout |
| 3 | Dashboard and calls list, minimal authorized aggregate/list APIs if approved | Real data, filter/pagination/empty/error/role tests |
| 4 | Upload and processing tracker | Actual mock-backend pipeline through infra, progress/duplicate/failure tests |
| 5 | Call detail, media/transcript/evidence/predictions/complaints | Actual persisted synthetic records, range/seek/access tests, multi/zero complaint states |
| 6 | Review queue/detail | Actual approval/correction/rejection supported actions, concurrent/idempotency tests, persisted ticket |
| 7 | Tickets and department views | Actual scoped lifecycle, assignment, conflict/authorization/history tests |
| 8 | Admin/basic analytics | Actual scoped permitted data/mutations, real aggregate semantics |
| 9 | UX polish, actual browser visual checks, local docs, focused cross-flow tests | Inspected screenshots, keyboard/RTL, review-ready candidate |
| 10 | Independent review, fixes, complete final suite and report | A01–A14 final evidence, acceptance pending user |

## Test reuse and selection

Use existing Part 1/2 fixtures, helpers, seed users, mock providers, actual infrastructure harness, existing pytest test markers and coverage gates. Baseline: inspect prior reports + run small representative relevant checks and record revision. New focused tests for every new/changed behavior and negative/security/failure paths. Do not re-run all tests after each small UI change; expand immediately for shared auth/API schema/database/worker/state/security changes. No changing expected behavior solely to pass tests or disabling existing assertions. Existing GPU/API tests may be separate opt-in, not falsely marked passed. Real model inference evidence from Part 2 can be reused only if candidate changes do not affect those paths. No new paid GapGPT call without explicit user authorization; if required evidence is invalidated, block acceptance until resolved.

## Required automated coverage

- Unit: labels and unknown enums, localized dates/filter boundaries, error mapping, pagination/cursors, query keys, role/action mapping, formatting raw scores, evidence/time mapping, upload validation, idempotency and safe retries, polling termination, metric denominators.
- Component (Testing Library): loading/empty/error/forbidden states, keyboard/dialog focus, accessible forms, dashboard, table sorting/filter controls, upload cancel/progress, timeline, transcript/complaints (multi/zero), human decision and ticket actions, stale state/error. Network mocks only for isolated tests, not integrated proof.
- API/backend: actual OpenAPI schema/types drift, route auth, scoped aggregation/list, audio range and signed URL expiry/authorization, forbidden nested objects, cross-department isolation, input validation, concurrency/state transitions, duplicate upload/review/ticket prevention, backward compatibility, data migrations if any. Reuse actual PostgreSQL/MinIO/Keycloak/RabbitMQ etc where mandated. Test permission negatives by direct API calls as well as UI.
- Browser E2E (Playwright): real running frontend + actual backend + auth and required services, existing offline/mock AI providers with synthetic data. No route interception replacing core backend in integrated E2E; limited fault injection allowed for explicit separate error tests. Seed users/calls via real fixtures. One compact end-to-end journey and complementary role/error cases; verify persisted results through authorized API/test harness. No redundant browser matrices for every trivial test, but desktop and narrow visual checks required. Do not use shared real customer accounts/data. Avoid dependence on live GapGPT/GPU.

## Browser scenarios (minimum)

1. Operator logs in through Keycloak, upload valid small synthetic audio, real job progresses through mock pipeline; reload while processing, display actual completed/review-pending status; inspect original transcript, evidence, summary and predictions; playback/seek where authorized.
2. Reviewer logs in separately, opens review, approves or corrects according to seeded scenario; persisted exactly one expected ticket and review history; double-submit/conflict tested at suitable backend/integration layer, no fake success. Complementary reject/zero-complaint/multiple-complaint cases through fixture/targeted tests.
3. Authorized department manager/employee sees only own tickets, assignment/status/resolution per actual policy; verify persisted state; user from other department direct link/API denied, no unauthorized audio/transcript/aggregate leakage. Manager/admin permitted dashboard and restricted user denied admin actions.
4. Authentication expiration/refresh/logout, protected route/deep link reload, invalid file, network/processing error, empty results, stale mutation and retry handling; no token/secret leakage.

Record exact scenario coverage and results; test failures remain failures. Test accessibility via automated checks (e.g. axe if approved small dependency) plus manual keyboard, visible focus, contrast and RTL mixed-direction inspection. Inspect actual rendered views and console/network at 1440x900 and 390x844 minimum; optionally 768 and 1280 for layout. Capture sanitized local screenshots; verify responsive sidebar, table contained scroll, dialogs, transcript/evidence navigation, labels and charts. Browser visual testing is separate from tests of behavior. Do not claim accessibility certification.

## Final mandatory verification (after review and corrections)

Run complete applicable Part 1+2+3A offline backend regression (unit, integration, security, resilience, mock E2E, actual local infrastructure where required), full frontend unit/component, actual browser E2E, TypeScript strict typecheck, lint/format, build, OpenAPI drift, existing mandatory coverage and agreed frontend coverage. Define frontend coverage target in approved plan, prioritize critical branches, report actual line/branch metrics; no arbitrary threshold reduction or excluding difficult code. Run original global backend quality gates. If browser/infrastructure unavailable, document exact blocked command and setup; cannot declare final acceptance. Use valid prior real AI evidence or request authorization for necessary re-verification. Run full suite once on final candidate normally; repeat affected/full gates if subsequent material changes invalidate it. Record Git candidate identity, dependency/config fingerprints, commands/exit/counts, logs, screenshots, skips/deselections with reasons, gate table, and user limitations. No fake results, no new paid calls, no production data. Independent review precedes final full suite. Tag only after user approval.
