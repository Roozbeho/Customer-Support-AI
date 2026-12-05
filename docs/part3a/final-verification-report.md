# Part 3A final verification

**VERIFIED AND ACCEPTED LOCALLY ON DECEMBER 3, 2026.**

Hosted CI execution and external runner provisioning are deferred to Part 3C by user decision. The independent re-review remains the historical record of the reviewed candidate. [Independent re-review](final-re-review.md)

## Amended candidate · December 3, 2026

Branch `feature/part3a-frontend`, approved plan `cad97e40edf138d36957b7fc94909970c040c889` and Part 2 baseline `9f39f0025009037db09cc71941d1500a2fb3d180`. The current evidence fingerprints the shared uncommitted candidate.

| Evidence | Candidate SHA-256 | Inputs |
|---|---|---|
| Backend · 117 paths | `c3161bb4765bf9da7c6b5077c1aa40bdd99eefcff7069de84b6ccfee60e02d47` | [Files](../../artifacts/support-test-6277b14b1772adb5/candidate.json) · [Runtime](../../artifacts/support-test-6277b14b1772adb5/runtime.json) · [Offline inputs](../../artifacts/support-test-6277b14b1772adb5/offline-inputs.json) |
| Authenticated browser · 242 paths, including built assets | `3598bb90d3edbb58f33274b2c64c649f224f2fbf2b56a763a5d6858cce4a4e91` | [Files](../../artifacts/support-test-38a29ea6ec03bd5a/candidate.json) · [Runtime](../../artifacts/support-test-38a29ea6ec03bd5a/runtime.json) · [Offline inputs](../../artifacts/support-test-38a29ea6ec03bd5a/offline-inputs.json) |

Both manifests matched their worktree paths when rehashed. The launcher includes the Docker ignore file, Alembic configuration, both relevant workflows in their gate scopes, and exact infrastructure and browser versions in the runtime manifests. Both runs used the same application image, `sha256:6ff2008455e424b701fdb5bf5d5e733bf34de7551b2f93252f0f9e9d48e4d546` for linux/amd64. Local tools were Python 3.12.16, Node 26.7.0, npm 11.19.0, Compose 2.22.0, Playwright 1.62.1 and Chromium 151.0.7922.34.

### Re-review remediation

| Finding | Current disposition |
|---|---|
| CR-01 | The pinned canonical offline target built on the amended source and ran both live environments. |
| CR-02 | The standard V8 scope passed with 91.36% lines and 82.98% branches. The 85% and 75% thresholds remain in force. |
| CR-03 | Final 429 and 503 delays survive another manual check and cancellation. Authenticated upload recovery after a pre-storage disconnect and re-login reused the original key and persisted one initial job. Earlier lost-response and tab-close cases passed again. |
| CR-04 | Version checks and replay behavior passed in the full regression. The live review receipt tests verified expiration and current role denial. |
| CR-05 | Real two-tab playback stopped on same-session logout. Both revocations returned 204 and replay with either previous cookie returned 401. An independent login retained its 206 range access. Native playback recovered after Redis expired the grant during playback. |
| CR-06 | The live filter and history-navigation regressions passed. |
| CR-07 | The selected-run transcript page preserves timing and provenance and supports an addressable exact segment. Live PostgreSQL covered Unicode offsets, null legacy offsets and persisted real-shaped synthetic timing. Chromium verified the exact segment and retained draft choices across pages. |
| CR-08 | Added six typed PostgreSQL keyset operations and explicit compact workspace flags. Legacy defaults and arrays are preserved. Live pagination tested 100-plus seeded records per collection, reverse revisions, cursor scope and stable order. Chromium verified revocation between pages. [Contracts](api-contract-map.md#additive-history-paging) |
| CR-09 | Real mobile department create/edit, protected edge paths and responsive controls passed again. |
| CR-10 | The amended SPA reads bind generated paths, query parameters and response types. OpenAPI covers protected paging and lookup errors, range headers and cookie security, version conflicts and upload admission responses. Unchanged features retain the existing transport. |
| CR-11 | Prior mixed-role parity remains applicable. Department-scoped analytics parity and protected child reads passed in the live final regression. |
| CR-12 | The final regression passed stale and uncertain command coverage. |
| CR-13 | Relevant shared tests and infrastructure are fingerprinted. Hosted CI and external runner provisioning are deferred to Part 3C. |
| CR-14 | Browser verification exercised the changed history, exact evidence, RTL and correction dialog. Native 200% zoom measured 720 CSS pixels with equal layout and scroll widths. |

### Amended gates and commands

| Gate | Command and result |
|---|---|
| Canonical offline | Both runs used `docker buildx build --network none --pull=false --load --target offline`, the pinned FFmpeg image and the checked uv wheel cache. The build-input manifests match. Both isolated environments ran the built image. |
| Backend smoke, regression and coverage | `make verify COMPOSE=docker-compose VERIFY_ARGS=--offline-build`. Exit 0. **262 passed in 856.30 s**, zero skips or deselections. Separate E15 smoke passed in 29.12 s with 261 out-of-selection deselections. Ruff lint and format and mypy passed. **5,506/6,252 lines (88.07%)** and **1,194/1,690 branches (70.65%)**. All five critical groups exceeded 90% lines. [Coverage JSON](../../artifacts/support-test-6277b14b1772adb5/coverage.json) · [Log](../../artifacts/part3a/amended-backend-final.log) |
| Frontend unit/component and coverage | `npm --prefix frontend run test:coverage -- --maxWorkers=1`. Exit 0. **139 passed in 25 files** in 200.19 s, zero skips. **1,132/1,239 lines (91.36%)** and **1,039/1,252 branches (82.98%)**. [Log](../../artifacts/part3a/amended-frontend-coverage-v2.log) |
| Global frontend quality | ESLint, TypeScript, Prettier, byte-for-byte OpenAPI drift and `git diff --check` passed. `npm --prefix frontend run build` passed with the existing Vite chunk-size notice. [Quality](../../artifacts/part3a/amended-frontend-quality-v2.log) · [Build](../../artifacts/part3a/amended-build-v2.log) |
| Authenticated browser | `.venv/bin/python scripts/isolated_gate.py --compose docker-compose --offline-build --frontend-e2e --keep-running`. Exit 0, **18 passed in 1.4 min**, zero skips. The isolated fixture passed in 7.38 s. E15 passed in 19.64 s with 261 out-of-selection deselections. The held stack was used for supplemental checks and taken down. [Log](../../artifacts/part3a/amended-browser-final-v2.log) · [Teardown](../../artifacts/part3a/amended-browser-teardown.log) |
| Page and aggregate plans | `EXPLAIN (ANALYZE, BUFFERS)` against 12,000 synthetic issues in a rolled-back transaction. Department ticket aggregate 22.904 ms, latest complaint aggregate 47.438 ms, eligible issue continuation 0.375 ms and related complaint lookup 0.154 ms. These are local fixture observations. [SQL](../../artifacts/part3a/amended-scope-plans.sql) · [Results](../../artifacts/part3a/amended-scope-plans.log) |
| Visual and accessibility | Inspected exact evidence captures at 1440×900 and 390×844, mixed-direction text and the paged review dialog. Native Chrome zoom reported 200%, 720 CSS pixels and no horizontal page overflow. Integrated assertions cover keyboard navigation and denial, and the broader suite retains axe and viewport coverage. [Headful zoom](../../artifacts/part3a/amended-visual-x11-zoom.log) · [200% capture](../../artifacts/support-test-38a29ea6ec03bd5a/browser/visual-x11-zoom-200.png) · [Captures](../../artifacts/support-test-38a29ea6ec03bd5a/browser/) |

The earlier attempted runs exposed a missing Python fixture import, test traffic above the real Nginx request limit, component fixtures that still returned legacy arrays, and two browser test setup errors. The last browser run corrected the grant update payload and forced a fresh native media request for the expiry case. The first coverage run also recorded two existing component timeouts while multiple isolated stacks were starting. The final coverage run started after the integrated browser scenarios completed.

The [local runbook](../../PART3A-README.md) applies with the pinned cached inputs. No new acquisitions, model executions or paid GapGPT requests occurred. The Part 2 provider and worker paths were unchanged, so their existing real-provider evidence and four historical settlements still apply. The authenticated runs used mock providers and synthetic records. Hosted CI and external runner provisioning remain deferred to Part 3C with local CI-equivalent gates retained. The user authorized the local release commit and annotated tag `v0.3.0-part3a`. Part 3B awaits separate authorization.

The critical backend line groups were auth 92.13%, routing 92.50%, workflow state 94.44%, idempotency 92.70% and outbox 98.73%. Coverage's 100 skipped entries during combine were duplicate process data files. The pytest regressions recorded zero skipped tests.

The build still emits Vite's existing large-chunk notice. Interrupted sign-out cleanup retains the approved token-bound media expiry. Legacy full collections remain available to existing consumers. Production load qualification follows in Part 3C.

### A01–A14 amended-candidate status

| Gate | Decision and evidence |
|---|---|
| A01 · candidate and plan | Verified. The current backend and browser manifests match the inspected worktree. The additive contract is documented alongside the approved plan. |
| A02 · locked build | Passed locally. Cached inputs, canonical network-disabled Docker build, production frontend build, static asset and edge smoke checks passed. |
| A03 · identity | Passed locally. Real Keycloak login, refresh, protected reload, denial, logout and cross-tab handling passed. The previously verified imported-realm update and browser storage checks still apply. |
| A04 · dashboard | Scoped ticket and latest-complaint query plans were measured on PostgreSQL. Tehran cohort and mixed-role evidence is available. Department ticket and complaint drill-down totals matched the dashboard under the same date and active department scope. |
| A05 · upload | Passed the authenticated pre-storage interruption, re-login, same-key recovery, lost response and closed-tab cases. Final component tests verified the long 429 and 503 cooldowns and cancellation. The complete live upload regression passed. |
| A06 · native media and selected history | Passed authenticated 206 playback and seeking, logout cleanup and Redis expiry with native recovery. Authorized selected-run paging, exact segment lookup and denial passed in PostgreSQL and Chromium. |
| A07 · immutable results | Exact source navigation, timestamp-source and provenance projection, Unicode offsets and legacy arrays passed. The live regression confirmed queued-empty and reprocessed transcripts, cross-run target denial and unchanged original results. |
| A08 · review | Authenticated assignment, decision outcome and cross-page draft evidence passed. The live API confirmed review history and choice paging, restricted reviewer denial, receipt expiry and current role denial. |
| A09 · ticket and department | Live role workflows and denial after a grant change between pages passed. PostgreSQL verified manager and department field masks, related complaint scope and the 100-plus department directory. |
| A10 · administration | Passed locally. Actual responsive department create and update, audit navigation, role denial and edge reservation checks passed. |
| A11 · visual and accessibility | Passed the exercised local dimensions and keyboard and axe checks. Exact evidence was visually inspected at 1440×900 and 390×844, along with the paged review dialog. Native 200% zoom verified RTL reflow and a 720 CSS-pixel viewport without horizontal overflow. |
| A12 · global verification | Browser, canonical builds and frontend static checks passed. The full offline backend regression, frontend unit and component suite, both coverage gates and local CI-equivalent static checks passed. Hosted CI and external runner provisioning are deferred to Part 3C. |
| A13 · acquisition and privacy | Passed for this scope. Cached local assets were reused, scoped historical reads are protected and no-store, and historical Part 2 provider evidence remains valid. |
| A14 · final acceptance | All mandatory local gates passed on the amended candidate. The user confirmed final independent local acceptance and approved the local release commit and tag on December 3, 2026. |

## Reviewed candidate evidence · historical

Branch `feature/part3a-frontend`, based on approved plan commit
`cad97e40edf138d36957b7fc94909970c040c889` and Part 2 baseline
`9f39f0025009037db09cc71941d1500a2fb3d180`. The candidate remains in the
shared worktree. No commit, tag or push.

### Findings and current evidence

| Finding | Current disposition |
|---|---|
| CR-01 | Fixed. The tracked offline Dockerfile target builds current locked application source. The complete backend gate passed on that image. A missing input is refused before a build. |
| CR-02 | Fixed. The standard coverage gate passed with 135 tests, 90.30% lines and 81.59% branches. |
| CR-03 | Fixed the operation identity loss. Same-origin claims are serialized, actor-bound references survive tabs and session loss, and restoration reconciles before sending. Retry-After, cancellation, input mismatch and a guarded abandonment command are tested. Live tests verify a reserved attempt cannot be abandoned, an expired or absent attempt is fenced, and an accepted attempt returns the original receipt. |
| CR-04 | Fixed stale confirmation and stale replay. Review, ticket and job forms are tied to the version shown when opened. Existing live integration tests prove concurrent review dispositions yield one success, one conflict and one applicable ticket. |
| CR-05 | Fixed player mint serialization, grant ownership and native recovery. Tests exercise delayed teardown, repeated recovery and independent same-call grants across tabs. Live probes verified expiry, rotation, wrong-call isolation, Redis outage and denial after enrollment revocation. |
| CR-06 | Fixed. Live Chromium verified HTTP 200 after department clear, absence of the dependent role, and browser back navigation. The component suite verifies the exact Tehran cohort survives independent edits. |
| CR-07 | The selected complaint deep link follows its generating run. The views show policy, alignment raw scores and runtime, original and revised evidence, and audit actor. Persisted original revisions and restricted correction have live coverage. The complete real-shaped immutable run matrix remains open. |
| CR-08 | Cursor paging covers run, customer, reviewer, assignee and active department selectors, and the previous page remains reachable after deletion. Captured representative manager call/list PostgreSQL plans with two date windows. Department complaint/ticket plans and server-side history bounds remain open. |
| CR-09 | Fixed and browser-tested. Responsive controls passed axe at 1,440, 390 and 320 CSS pixels. The edge redirects only exact `/admin/` and keeps Keycloak administrative subpaths private. |
| CR-10 | The status and abandonment client contracts bind to generated operations. OpenAPI now documents the registration union, legacy and selected transcript shapes, and audio range headers. Wider generated operation typing and error status coverage remain open. |
| CR-11 | Combined roles retain existing union visibility for complaint lists and general analytics. Active department ticket predicates and selected department filters are preserved. Documented the decision and added combined-role unit verification. Live tests confirmed complaint list/count parity for mixed grants and selected department filtering. |
| CR-12 | Changed department create/edit and reviewer assignment to stop repeat sends after uncertain or stale results. Review replay requires the exact original payload and key and an authoritative check for the original version and capability. Tests exercise blocked changes and safe request-reference display. |
| CR-13 | Narrowed mutation query invalidation, extracted selector paging and refreshed short-lived browser tokens before late workflow assertions. Hosted runner provisioning and execution remain unverified. |
| CR-14 | Added localized titles and route focus, exposed the manager customer filter and exercised RTL layouts, native audio/evidence, reduced-width controls and mixed-direction evidence. Reduced motion and 640-CSS-pixel reflow at DPR 2 passed. The full browser zoom matrix remains open. |

### Commands and evidence

All live commands use the pinned local image registry and synthetic Keycloak
image. Live verification uses the mock-provider profile. Python and model
environment flags are offline.

```bash
export SUPPORT_LIBRARY_REGISTRY=public.ecr.aws/docker/library
export SUPPORT_KEYCLOAK_IMAGE=support-m02-keycloak:26.8.2-75b5c435a83b
export UV_OFFLINE=1 UV_NO_SYNC=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
make verify COMPOSE=docker-compose VERIFY_ARGS=--offline-build
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend run format:check
npm --prefix frontend run api:check
npm --prefix frontend run test:coverage -- --maxWorkers=1
npm --prefix frontend run build
.venv/bin/python scripts/isolated_gate.py --compose docker-compose --offline-build --frontend-e2e
git diff --check
```

- Backend final candidate. All **259** tests passed in 729.22 seconds, with zero skipped. Separate E15 smoke passed with 258 out-of-selection deselections. Ruff lint/format and mypy passed. Backend thresholds passed with **86.69% lines** and **67.83% branches**, and all five required critical groups had at least 90% line coverage. This run covers PostgreSQL, SeaweedFS, RabbitMQ, Celery, Redis, Keycloak and Nginx. [Complete run and coverage](../../artifacts/part3a/fixes-backend-regression-final.log) · [Candidate fingerprint](../../artifacts/support-test-bcc9454e54fb5761/candidate.json)
- Canonical offline build. The tracked Dockerfile packaged the current application and locked dependencies with `--network none --pull=false --load --target offline`. The verified lock, cache fingerprint and FFmpeg image digest are recorded in the input manifest. The same gate with `SUPPORT_OFFLINE_UV_CACHE=/nonexistent/support-part3a-cache` refused the missing input before building. [Build inputs](../../artifacts/support-test-bcc9454e54fb5761/offline-inputs.json) · [Missing-input refusal](../../artifacts/part3a/fixes-cold-cache.log)
- Frontend toolchain. Node **26.7.0**, npm **11.19.0**, Playwright **1.62.1**, cached Chromium build **1234**, React **19.3.1**, Vite **8.4.1**, TypeScript **5.9.3** and Ant Design **6.7.2**. ESLint, TypeScript, Prettier, contract drift and the Vite production build passed. Vite emitted a chunk size notice. [Quality](../../artifacts/part3a/fixes-frontend-quality-v7.log) · [Production build](../../artifacts/part3a/fixes-spa-build-v7.log)
- Frontend final coverage. **135 passed**, 25 files, zero skipped. **90.30% lines** (1,081/1,197) and **81.59% branches** (1,002/1,228). The unchanged thresholds are 85% and 75%. [Coverage output](../../artifacts/part3a/fixes-frontend-coverage-final.log)
- Chromium final candidate. **13 passed** in 49.3 seconds, zero skipped. The canonical run also passed E15 (258 deselected by marker) and the isolated fixture. It exercised actual Keycloak PKCE, enrollment denial and refresh, WAV upload and interrupted receipt recovery, audio ranges and per-tab grant isolation, evidence/review/ticket resolution, real ticket filter clearing, and mobile administration create/edit. [Playwright log](../../artifacts/part3a/fixes-browser-v7.log) · [Final fingerprint](../../artifacts/support-test-1e7314ecaf5e82e2/candidate.json)
- Visual and accessibility verification. Inspected the rendered desktop overview and narrow admin and review pages, then the final 768-pixel dashboard, 390-pixel ticket history and 390-pixel modal. The canonical run covered 1,440, 1,280, 768, 390 and 320 CSS pixels and checked the admin panel and open editor with axe. A separate Chromium probe verified keyboard drawer focus and axe, reduced motion at DPR 2 and a 640 CSS pixel layout, the live empty state, a simulated 503 and retry, and live cross-tab logout and browser storage checks. [Screenshots](../../artifacts/support-test-1e7314ecaf5e82e2/browser/) · [Supplemental browser results](../../artifacts/part3a/fixes-browser-supplemental.log)
- Supplemental isolated API probes. Applied the partial Keycloak client update twice to a synthetic existing realm and completed exact SPA authorization-code flow afterward. Verified player grant TTL, old-cookie rotation, cache expiry, wrong-call denial, Redis outage, direct bearer media compatibility and active enrollment revocation. A synthetic mixed-role workflow confirmed complaint count/list parity and full-call denial. [Keycloak](../../artifacts/part3a/fixes-imported-keycloak-client.log) · [Media](../../artifacts/part3a/fixes-media-live-probe-v2.log) · [Combined scope](../../artifacts/part3a/fixes-mixed-scope-probe.log)
- Candidate identity. The backend manifest lists 114 matching paths. SHA-256 `9369c71f262f292cd079bd19dd0cfb26433fe3a9f3e40a6a36d4de3f256f6ad7`. The browser manifest lists 235 matching paths. SHA-256 `a583ecbcdecb5843015d817e2a238ae7455ac370b0b8fc7951a8a1b4fc7ab96b`. The checked npm lock SHA-256 is `20c37c93492a53b98b3660f26b198922b425bce9eb131f316886930a269c71f1`. `git diff --check` passed.
- PostgreSQL query plans. Used the current call projection, date filter and latest-job expression in an isolated rollback-only transaction with 12,000 synthetic calls and 24,000 jobs, with tied recording times. At one and 90 days respectively, aggregate execution was 1.74 and 25.68 ms and paged failed-call list execution was 1.45 and 23.57 ms. These are local measurements for a manager call cohort. [Plans with buffers](../../artifacts/part3a/fixes-dashboard-query-plans.log)
- Acquisition and AI. Zero new downloads or installations, paid GapGPT requests and model executions. PyTorch **2.15.0** and the Mizan-v3-3B and Taraneh-WLarge weights were already local. Worker/inference/provider source and historical paid request evidence remain unchanged. The cumulative Part 2 historical ledger records four reservations and four settlements. [Part 2 handoff](../part2/08-progress-and-handoff.md)
- Configure and run the locked local workspace with the [runbook](../../PART3A-README.md). Part 3B and Part 3C remain deferred. The working tree has no configured remote. Hosted CI verification needs external runner/repository access and has no local substitute.

### A01–A14

| Gate | State |
|---|---|
| A01 | Passed locally. Approved baseline, contract map and exact candidate fingerprints recorded. |
| A02 | Passed locally. Canonical offline build, locked SPA build and smoke passed using the reviewed inputs. |
| A03 | Passed the exercised live identity scenarios. Real PKCE, active enrollment revocation, refresh, prior-realm update, cross-tab logout and authorization/storage checks passed. |
| A04 | Partial. Exact Tehran cohort tests, scoped mixed-role parity and representative manager call plans passed. Representative department complaint/ticket plans remain open. |
| A05 | Passed the core upload/reconciliation cases. Live equivalent-request convergence, lost response/tab closure, durable registration and active/expired lease abandonment passed. The full prior-login and pre-storage browser fault matrix remains partial. |
| A06 | Partial. Native ranges and evidence navigation, isolated expiry, rotation, scope loss, Redis outage and per-tab grant release passed. The exhaustive combinations of partial/reprocessed runs and browser expiry during playback remain open. |
| A07 | Partial. Immutable revision and restricted evidence checks passed. Complete persisted real-shaped provenance cases and exact segment deep-linking remain open. |
| A08 | Partial. Live assigned review, one-ticket convergence, concurrent decision conflict, actor-bound receipt and correction scope passed. Receipt expiry and revocation combinations remain open. |
| A09 | Partial. Primary, supporting, terminal and transfer tests and browser resolution passed. Full above-100 directory and revocation combinations remain open. |
| A10 | Passed the exercised local administration cases. Real mobile create and versioned edit, policy/audit reads and role denials passed. |
| A11 | Partial. Primary and supplemental viewport, keyboard, reduced motion and axe checks passed. The exhaustive zoom and dialog/state matrix remains open. |
| A12 | Local gates passed. Hosted execution was unverified at this earlier checkpoint. |
| A13 | Passed. No paid calls, models or PyTorch downloads, or new inference. Earlier Part 2 provider evidence remains applicable. |
| A14 | Incomplete. Review and final local evidence recorded. The independent re-review recorded the remaining contract and verification scope at this checkpoint. |

Bounding the legacy histories would change the existing response contract if
applied in place. The approved compatibility decision preserves those
responses. Completing CR-08 requires review of an additive paged history
contract, followed by its implementation and verification. The wider CR-10
operation/error contract inventory and the residual cases in the gate table
remain open. The later user decision defers hosted execution and runner provisioning to Part 3C.

## December 3, 2026 · Call summary follow-up

| Gate | Actual result |
|---|---|
| Focused backend and frontend | 68 provider and contract tests passed. Eight call-results component tests passed. Ruff, mypy, TypeScript, ESLint, formatting, OpenAPI drift and SPA build passed. |
| Live synthetic browser and durable review | The canonical offline-built stack passed one browser test and one durable integration test for the same upload. PostgreSQL held one reservation and one shared result. The browser displayed four grounded highlights and reloaded the same values. The test verified classification, original evidence and one ticket after reviewer approval. |
| Offline browser regression | All 18 Playwright scenarios passed on the canonical isolated stack. Its E15 smoke and browser seed check also passed. |
| Full frontend coverage | All 143 tests passed with 91.41% line and 83.14% branch coverage using `npm run test:coverage -- --maxWorkers=1` from `frontend/`. Earlier runs concurrent with browser or GPU work saw test timing failures. The passing run used the same tests and assertions. |
| Full offline backend coverage | The canonical `scripts/isolated_gate.py --compose docker-compose --offline-build --coverage` run collected 269 tests. Recovered combined coverage of 88.55% lines and 71.68% branches and reran the coverage gate successfully. All five critical groups exceeded 90% line coverage. The candidate matched all 117 backend manifest entries. The pytest failure cache was empty, but the temporary terminal log was unavailable after resuming, so the exact final pytest totals could not be recovered. |
| Visual inspection and export scope | Inspected the rendered Persian summary at 1440×900 and 390×844. The isolated test used only the pinned synthetic fixture. GapGPT settled one new request. No new dependencies, images or model weights were acquired. |

The live log is `artifacts/support-test-024fc435e5352b12/follow-up-live.log`. The two viewport captures are in that run's `browser/` folder. The live manifest's application, browser and fixture inputs match the final candidate. Subsequent changes were confined to test files. The offline browser and frontend logs are in `artifacts/support-test-318fecae8a749e2c/`. Backend coverage and the matching manifest are in `artifacts/support-test-c8997a81f243b211/`. See the [API ledger](../part2/08-progress-and-handoff.md#live-api-budget-ledger) for paid attempt 5.

## December 5, 2026 · Customer transcript summarization

The running `support-real-local` instance was upgraded with the customer export overlay. Updated API and workers became healthy, with an edge readiness response and a successful TLS connection through the restricted provider proxy. The rollout retained the database, recordings, edge, and running GPU supervisor. The API has the policy flag and the text worker alone receives the GapGPT credential. [Deployment guide](../part2/local-ml-runtime.md#company-authorized-customer-summaries)

| Check | Observed result |
|---|---|
| Real customer-mode browser path using a synthetic recording | Playwright **1 passed in 1.1 minutes** on an isolated project. One live GapGPT response returned HTTP 200 and `stop` in 24.384 s. PostgreSQL held one request reservation and one reusable result. Three grounded highlights were visible at 1440×900 and after reload at 390×844. Taraneh ran on CUDA FP16 and Mizan reported native NF4 double quantization. The job reached `NEEDS_REVIEW`. [Evidence](../../artifacts/gapgpt-customer-live-complete.Pnsjbo.log) |
| Worker independence and durable retry behavior | The live database recorded classification and extraction both running with one provider reservation. The targeted suite passed 7 PostgreSQL tests, including synthetic full-text payload capture, saved response reuse and summary persistence before classification finished. E15 passed. [Overlap](../../artifacts/support-test-56e1f1e8aeaf0e0f/concurrency-observation.log) · [Targeted suite](../../artifacts/gapgpt-customer-verify.achKCU.log) |
| Offline frontend and quality | 143 tests passed at two workers with 91.41% line and 83.14% branch coverage. TypeScript, ESLint, Prettier, OpenAPI drift, Ruff, mypy and `git diff --check` passed. The unrestricted frontend run had six timeout or loading-state failures and passed on rerun without changes to assertions. [Frontend regression](../../artifacts/gapgpt-customer-frontend.B3ZmWq.log) |
| Complete offline backend and coverage | The canonical offline-built stack passed all 271 tests in 804.71 s. Application coverage reached 88.73% lines and 72.09% branches. Auth, routing, workflow state, idempotency, and outbox all exceeded 90% line coverage. The eight changed implementation files matched their copies in the deployed API and all three workers. [Offline backend regression](../../artifacts/gapgpt-customer-coverage.3pWoic.log) |
