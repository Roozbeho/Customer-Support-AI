# 08 — Part 3A progress and handoff

**PART 3A — LOCAL ACCEPTANCE PASSED**

**HOSTED CI — DEFERRED TO PART 3C**

## Baseline and approved candidate
- Part 2 baseline: `9f39f0025009037db09cc71941d1500a2fb3d180`, untagged.
- Branch/worktree: `feature/part3a-frontend` from approved plan commit `cad97e40edf138d36957b7fc94909970c040c889`. Implementation changes are in the shared worktree.
- Plan and independent review approved December 2, 2026. The documentation commit containing this ledger is the implementation branch point.
- Verification candidates are fingerprinted per run in the ignored evidence directories below. Node 26.7.0, npm 11.19.0, Compose v2.22.0, Playwright 1.62.1, Chromium 151.0.7922.34.
- Existing real AI evidence: see repository map and the independent review. Recheck candidate impact at verification. Zero Part 3A paid attempts authorized.

## Repository and API maps
See the [repository map](repository-map.md) and [API contract map](api-contract-map.md). Record only relevant changes here (file/symbol, dependency/test impacts). Do not copy entire code or all docs.

## Milestones
| Stage | Status | Evidence / next action |
|---|---|---|
| 0 baseline/planning | Approved | Independent review R01–R11 accepted. |
| 1 foundation | Focused shell and edge gates passed | RTL shell, mobile drawer, reserved routes, hashed asset and HTML headers. Initial first browser run passed the edge test and failed the mobile pointer step because the focused skip link obscured the menu. The keyboard sequence passed on rerun. |
| 2 auth | Core browser flow passed, additional checks pending | Real PKCE login, renewal, deep-link reload, logout, missing bearer and unenrolled identity. Existing-realm provisioning and disabled/role regression checks remain pending. |
| 3 dashboard/calls | Focused live calls and aggregate gate passed | Actual PostgreSQL call totals matched the half-open Tehran cohort, latest job, and oldest-first cursor. Representative query plans and final parity across roles and drill-downs remain pending. |
| 4 upload/tracker | Focused browser flows passed | Durable `202`, queued reload, real worker progression, client-side file validation and reconciliation after a deliberately lost accepted response. |
| 5 detail/complaints | Focused browser playback and evidence passed | Per-call browser cookie, actual 206 response and seek from zero to eight seconds, explicit invalid bearer and cross-site denial, 416 range check, run-selected transcript, original evidence highlighting and selected-run job history. |
| 6 review | Focused live API and browser passed | Actor-bound receipt, reviewer evidence bound, manager assignment, assigned reviewer approval and one persisted ticket. |
| 7 tickets/department | Focused live API and browser passed | Primary manager assigned, assigned employee transitioned and resolved, scoped history confirmed, supporting-only actions withheld, cross-department detail and audio reads denied. |
| 8 admin/analytics | Implemented with focused browser access evidence | Actual permitted administration tabs, overview and audit. Auditor and disabled identity browser checks passed. Department create/edit is implemented. Its browser mutation flow still needs evidence. |
| 9 UI/E2E review-ready | Passed focused browser gate | All 9 Playwright scenarios passed on the isolated cached runtime. Inspected RTL captures at 1440×900 and 390×844, exercised responsive reflow and keyboard navigation. |
| 10 review/final | Independent review complete. Fixes required. | See [CR-01–CR-14](code-review.md#findings), missing tests and A01–A14 follow-up in the review. Final regression remains open. |

## Mandatory manual download checkpoint
Status: no manual transfer required for the foundation. The approved `npm install --package-lock-only --ignore-scripts --no-audit --no-fund` metadata pass resolved 395 lock entries. Every package had an integrity hash and npm registry URL. The only install-script entries are Darwin-only `fsevents` versions. On Linux x64 glibc, 363 distinct candidate tarball URLs were bounded with `Range: bytes=0-0` and `Content-Range` before `npm ci`. The conservative total was **77,638,837 bytes** and the largest file was ECharts at **12,178,508 bytes**. Per-file evidence is in `artifacts/part3a/npm-tarball-sizes.json`. Initial lock SHA-256 `652ccab294b3e4d1c5adbef7f734f45bb0edca30ba70682ace4dc40a186971f1`. The updated lock pins the axe peer to the existing Playwright Core 1.62.1 and removes a duplicate package. Its SHA-256 is `20c37c93492a53b98b3660f26b198922b425bce9eb131f316886930a269c71f1`. Offline `npm ci` confirmed 366 installs in 8 s and made no transfers. Install added 367 package instances in 24 s including duplicates. The local tree and npm cache occupy 449 MiB and 502 MiB, respectively, including expanded registry metadata. Filesystems had 17.07 GB (workspace) and 10.27 GB (root) free at preflight.

The pinned infrastructure and Docker bases resolved locally. Cached Chromium 1234 and FFmpeg 1011 have installation markers and were reused. The canonical Dockerfile build under `--network none` missed the pinned FFmpeg cache key and exited at apt with code 100. A diagnostic canonical Dockerfile build using the original default-network cache key and a closed loopback HTTP(S) proxy hit all pinned apt and wheel layers on the unchanged backend and exited 0 without acquisition. The canonical no-network gate remains pending. Cached-runtime browser evidence is separate. See `artifacts/part3a/canonical-build-preflight.log` and `artifacts/part3a/canonical-build-cache-key.log`.

## Verification evidence ledger
| Gate/test | Exact command, exit/counts | Candidate identity/config/input | Evidence/log/screenshot | Validity / reason |
|---|---|---|---|---|
| Targeted backend baseline | Exit 0, 35 passed in 1.90 s and 35 passed in 1.68 s, zero skips | Current HEAD, offline | [Commands and scope](repository-map.md#recorded-baseline) | Focused host checks |
| Independent baseline rerun | Exit 0, 35 passed in 1.98 s, zero skips | Part 2 baseline, offline | [First command under recorded baseline](repository-map.md#recorded-baseline) | Verified |
| Frontend shell and identity | `npm --prefix frontend run typecheck`, `lint`, `api:check`, `test`, `build`. 12 unit/component tests passed, zero skips. | Stage 2 worktree | Local output | Coverage thresholds remain pending. Initial stage-1 coverage was 54.54% lines, 0% branches. |
| Isolated edge and real Keycloak | `.venv/bin/python scripts/isolated_gate.py --compose docker-compose --offline-build --frontend-e2e --cached-runtime-image support-ai-support-test-7254c9153644aaee:local`. E15 1 passed, 255 deselected. Playwright 4 passed in 12.0 s. | `artifacts/support-test-1b4dd41eb9bd296d/candidate.json` | `artifacts/part3a/identity-browser.log` and the run's `browser/` folder | Cached-runtime scope. Visually inspected RTL shell screenshots at 1440×900 and 390×844, including skip-link and drawer focus. P0 page inspection remains pending. |
| Dashboard and call cohort | `.venv/bin/python scripts/isolated_gate.py --compose docker-compose --offline-build --cached-runtime-image support-ai-support-test-7254c9153644aaee:local --focus tests/integration/test_frontend_dashboard.py --focus tests/integration/test_identity.py`. E15 1 passed, 256 deselected. Focused 4 passed in 11.59 s. | `artifacts/support-test-ef86e7556261c840/candidate.json` | `artifacts/part3a/overview-api.log` | Actual PostgreSQL, OIDC, edge and storage. Later media/auth changes require a targeted recheck. |
| Upload and processing | Isolated cached-runtime `--frontend-e2e`. E15 1 passed, 256 deselected. Playwright 5 passed in 29.4 s, including invalid file, real storage, queued reload and actual completion. | `artifacts/support-test-c9c2648e185b7b2e/candidate.json` | `artifacts/part3a/upload-browser.log` | Stage 4 candidate. |
| Workspace backend | Isolated cached-runtime `--focus tests/integration/test_ticketing.py --focus tests/integration/test_registration.py --focus tests/integration/test_frontend_dashboard.py`. E15 1 passed, 256 deselected. 27 focused live tests passed in 116.87 s. | `artifacts/support-test-210bd143582e75eb/candidate.json` | `artifacts/part3a/workspace-api.log` | Verified PostgreSQL, OIDC, workers, ticket/review access and actual domain effects. |
| Initial integrated workspace browser | Isolated cached-runtime `--frontend-e2e`. E15 1 passed, fixture provisioning 1 passed. Playwright 7 passed, 2 failed (virtual reviewer option and placeholder contrast). | `artifacts/support-test-a559328f33d0c50b/candidate.json` | `artifacts/part3a/workspace-browser.log` | Passed lost upload reconciliation, OIDC cases and auditor access. Inspected overview at 1440×900 and 390×844. |
| Review candidate browser | `.venv/bin/python scripts/isolated_gate.py --compose docker-compose --offline-build --frontend-e2e --cached-runtime-image support-ai-support-test-7254c9153644aaee:local`. E15 1 passed, 257 deselected. Fixture provisioning 1 passed. Playwright **9 passed in 34.4 s**, zero skips. | `artifacts/support-test-3c2aedf9250df129/candidate.json` (SHA-256 `11fd2253d7ec84f4e2e35c8b17bc6f3ece8087270672ab8b05179e3a7160f744`) | `artifacts/part3a/verified-candidate-browser.log`, `artifacts/support-test-3c2aedf9250df129/browser/` | Current product and test files match the fingerprint. |
| Focused host quality | Ruff lint/format and mypy passed. Selected OIDC/bootstrap/settings/multipart/realm update tests passed **36 in 1.89 s**. Frontend typecheck, lint, formatting, generated contract drift and Vite build passed. | Review worktree | Local output, `artifacts/part3a/verified-candidate-build.log` | Coverage measured separately. |
| Final full regression | not run | — | — | pending |
| Visual browser verification | Playwright real rendered pages at 1440×900 and 390×844. Overview DOM reflow also checked at 1280×800, 768×1024 and 320 CSS px. Keyboard skip/drawer and chart table passed. Overview axe scan reported zero selected-rule violations. | `artifacts/support-test-3c2aedf9250df129/candidate.json` | `artifacts/support-test-3c2aedf9250df129/browser/` | Reviewed chart, calls table, call evidence and playback, review, and resolved ticket. Fixed table overflow, contrast, status freshness and stage ordering. |

Record real infrastructure/browser/auth evidence separately from unit mocks. Record actual passed/failed/skipped/deselected counts and scope; don't fabricate. Reuse unchanged evidence only with documented impact analysis. Store screenshots and logs locally with synthetic data and ignore sensitive artifacts. No large terminal dumps.

## Review candidate contents

- `frontend/` contains the pinned React/TypeScript/Vite/Ant Design workspace, generated FastAPI contracts, scoped query and upload transport, actual Keycloak adapter, Persian RTL pages and focused tests.
- `compose.frontend.yaml`, `deploy/edge-nginx.conf.template`, and the realm client configuration integrate the host build and exact same-origin OIDC routes. `scripts/part3a_keycloak_client.py` prepares an idempotent partial update for imported realms. The focused fixture verified the update transform, and Playwright exercised fresh realm imports.
- Additive API changes cover scoped counts and cursor filters, registration status, recording sessions, exact run and complaint projections, review receipts and evidence guardrails, and ticket workspaces. No migration or provider changes were needed.
- The isolated browser gate fingerprints the built files and provisions role-specific synthetic identities through the actual enrollment endpoint. The Part 3A CI job targets a preprovisioned runner. Hosted execution remains unverified.

## Review, decisions and blockers
- User approved the reviewed plan, including the reviewer evidence authorization tightening, on December 2, 2026
- Independent architecture review complete. [R01–R11](architecture-review.md) are accepted.
- Canonical build preflight: in addition to the network-none FFmpeg cache-key miss, the current-source diagnostic with network blocked by a closed loopback proxy attempted to resolve the uncached locked `cryptography==50.0.2` wheel and exited 2. See `artifacts/part3a/canonical-build-candidate.log`. No package transfer occurred. Full verification requires the matching offline BuildKit prerequisites.
- Prompt 07 independent review is complete for the uncommitted candidate based on `cad97e4`. See [the review report](code-review.md). No release commit, tag or push.
- Frontend coverage measurement exited 1 after **32 passing tests**, with **24.97% lines and 16.96% branches**. The approved thresholds remain 85% and 75%. More unit/component coverage, full applicable regression, and canonical offline verification remain acceptance work.
- The first production build reports a Vite chunk over its 500 kB warning threshold. The app lazily loads feature routes and its modular chart. The local browser checks establish usability for the exercised screens.
- Representative larger PostgreSQL query plans, the live imported-realm admin update, and the full negative/concurrency and accessibility matrices await the remaining acceptance checks.
- Part 3B owns real notifications, SLA policy, CRM, telephony and standalone notes. Part 3C owns production rollout and capacity qualification.
- Live GapGPT budget: **0 new attempts used**. No weights, PyTorch or CUDA downloads or inference. Existing Part 2 provider, worker and policy code is outside the changed paths. The review change tightens evidence for an assigned nonmanager. The prior manager review path remains in place. Recheck evidence impact during independent verification.

## Independent review handoff · December 2, 2026

- **Disposition.** Ready for prompt 08 fixes. Acceptance remains pending. The [complete review](code-review.md) records 14 findings, including five High, seven Medium and two Low. Priority is the canonical offline path, frontend coverage, upload identity recovery, confirmation version binding, and media lifecycle. Live browser reproductions also found a ticket filter that returns 422 after clearing the department and a mobile admin tab axe violation.
- **Candidate.** `feature/part3a-frontend`, HEAD `cad97e40edf138d36957b7fc94909970c040c889`; all 213 recorded file hashes matched `artifacts/support-test-3c2aedf9250df129/candidate.json`. The historical 27-pass log belongs to a candidate with eight now-changed paths. The review did not rerun all 27. The current isolated live equivalent-upload concurrency regression passed 1 in 1.15 s.
- **Current evidence.** Repeated the cached-runtime browser gate with `--keep-running` for direct inspection. E15 1 passed with 257 deselected, role fixture 1 passed, Playwright **9 passed in 38.7 s**, zero skips. Rendered seven authenticated routes at 1440×900 and 390×844, all with Persian RTL and contained root reflow. Axe found the admin tab overflow violation. Synthetic services were stopped after inspection. Evidence is under `artifacts/support-test-cd3e17ebf780bfc9/` in `independent-suite.log`, `independent-browser.log`, `independent-targeted.log` and screenshots. Focused offline backend checks passed **36 in 2.45 s**. Frontend type/lint/format/OpenAPI and backend Ruff/mypy passed.
- **Coverage.** Independent `npm --prefix frontend run test:coverage` exited 1 after **32 passing tests**, zero skips, **255/1,021 lines (24.97%)**, **173/1,022 branches (16.92%)**. The earlier 16.96% log counted the same 173 covered branches over 1,020. The approved thresholds remain 85%/75%. The report names the exact unit/component scenarios and separate live assertions needed. [Required tests](code-review.md#tests-required-before-acceptance)
- **Build and manual-download checkpoint.** The unchanged canonical Dockerfile reproduced the network-none apt failure. A BuildKit uv cache probe exposed absent locked `botocore==1.44.12` in addition to the prior `cryptography==50.0.2` failure. The exact linux/amd64 wheels are in `artifacts/part3a/independent-runtime-wheels-linux-amd64.tsv` (53, **38,614,086 bytes**). The Debian snapshot `20261126T000000Z` closure for FFmpeg `7:7.1.5-0+deb13u1` is in `artifacts/part3a/independent-ffmpeg-closure-linux-amd64.tsv` (205 packages, **466,388,992 installed bytes**, cold wire bytes unknown). Current host **requires zero new transfer**. The verified dependency-only FFmpeg image is `support-ai-ffmpeg-deps:7.1.5-deb13-linux-amd64` at `sha256:865956c42064facbb53ad4950198edea27d0886d49a566a3e30ff35b2f1c8659`. The verified uv projection is `artifacts/part3a/independent-uv-runtime.cCYQR9` (123 MiB locally). The combined network-disabled diagnostic packaged current source and proved 54 installed distributions including the local project, 50 OpenAPI paths and pinned ffprobe. The tracked build still needs to consume those inputs. If a required local input cannot be recovered, the user-run fallback, commands, pins, checks and disk estimate are in the report. Account for all missing inputs together. The unknown cold Debian transfer triggers the 200 MB gate. [Canonical offline checkpoint](code-review.md#canonical-offline-build-and-acquisition-checkpoint)
- **Part 2 budget.** Four historical reservations and settlements in the original ledger (three succeeded and one failed). Part 3A uses zero new attempts, with no paid, model, CUDA or PyTorch activity during review. Part 2 provider and worker behavior is unchanged in the reviewed candidate. Reassess after materially affected fixes.
- **Next action.** Work through CR-01–CR-14 under prompt 08, reuse the prepared local build inputs, run affected focused tests and the added matrices, then complete A01–A14 on the exact corrected candidate. Canonical offline verification, required coverage, full integrated regression, accessibility and representative query plans are outstanding. No application edits, commit, tag or Part 3B work occurred during independent review.

## Resume protocol
Read AGENTS, addendum, approved plan, this progress file and 07; inspect current branch/diff, relevant paths and local environment drift. Verify completed checkpoints and evidence, resume first unverified milestone. No repeated downloads, repository scans, model loads, full regression or planning solely due to a new session. If a material gate is invalidated, rerun affected checks; if paid or prohibited downloads required, stop with documented request. Do not declare acceptance with blocked gates.

## Planning handoff

| Ledger item | Entry |
|---|---|
| Status | **APPROVED — READY FOR IMPLEMENTATION.** Stage 0 discovery, independent review and approval complete. |
| Baseline | `master` at `9f39f0025009037db09cc71941d1500a2fb3d180`, untagged. The approved pack is tracked in the documentation commit. No application or tracked-file changes made. |
| Actual evidence | OpenAPI 3.1.0, 40 documented paths. Focused offline backend run 35/35 in 1.90 s, current GapGPT stand-in unit run 35/35 in 1.68 s. Existing cached Chromium opened `about:blank`. Integrated SPA, browser E2E, and visual inspection are pending. |
| Existing real AI evidence | Preserve the reviewed Part 2 synthetic verification and the later cached-runtime fourth attempt. The canonical build caveat and report-versus-ledger discrepancy are recorded above. Zero new paid calls or model activity during planning. |
| Acquisition | Planning metadata and local cache inspection only. No package install, browser acquisition, image pull, or service startup. npm lock/graph sizing is pending foundation, with the checkpoint prepared above. |
| Next action | On the separate implementation turn, branch from this approved documentation commit and begin milestone 1 under prompt 05. Resolve the bounded metadata-only lock and acquisition preflight before installation. If triggered, persist the exact user-run checkpoint and wait. |

## Prompt 08 corrective work

The tracked canonical offline target now consumes the locally recovered UV
cache and pinned dependency-only FFmpeg image. The canonical smoke and absent
cache refusal passed. Upload operation persistence and inter-tab claims, stale
confirmation fencing, recording player ownership, dependent filters, selector
paging and responsive administration fixes are in the shared worktree.
See the [current verification ledger](final-verification-report.md) for all 14
finding dispositions, exact commands and acceptance status. No commit, tag,
transfers, paid calls or model activity.

The canonical Chromium candidate passed 11 scenarios. The expanded run passed
12 of 13, including ticket filter clearing and independent same-call media
grants. A department editor test's exact textbox name required adjustment
because Chromium includes the required marker. The first complete backend run
passed 254 tests and found four launcher import failures. All four passed after
the import fix. The complete backend retry is in progress. Coverage reached
74.57% lines and 62.15% branches with 103 passing tests before the upload,
department and review coverage additions. Both coverage thresholds remained
failing at that checkpoint. The latest candidate and all open gates are tracked
in the verification ledger.

## December 3 corrective verification

The canonical backend candidate passed 259 tests, E15, Ruff, mypy and every
required backend line-coverage threshold. Registration abandonment now
serializes with reservation and finalization in PostgreSQL. The frontend keeps
a pending operation until it sees the committed receipt or fence. The
review-assignment recovery path also prevents modified retries after an
uncertain result. The frontend coverage checkpoint passed both thresholds at
86.88% lines and 77.40% branches.

The live Chromium department editor saved both create and versioned edit.
The final name assertion matched the visible name and the edit button's
accessible text. That assertion is now scoped to the visible name. The final
browser run, frontend coverage and environment probes are recorded in the
[verification ledger](final-verification-report.md). Hosted CI has no remote
or runner access from this workspace. The working tree remains uncommitted.

Final canonical local execution passed 259 backend tests and the critical
coverage groups, 135 frontend tests with 90.30% line and 81.59% branch coverage,
and all 13 authenticated Playwright scenarios. Supplemental runs verified
imported-realm provisioning, media grant expiry and revocation, mixed-role
analytics parity, reduced motion, drawer accessibility, selected error and
empty states, and cross-tab logout. No downloads, paid requests, model
execution, commit, tag, or Part 3B changes.

Part 3A remains incomplete. The remaining review scope and acceptance cases
are listed in the [verification report](final-verification-report.md).
Preserving legacy history responses requires review of an additive paging
contract. External hosted CI and remote runner provisioning are explicitly
deferred to Part 3C by the user. Existing workflow configurations and local
CI-equivalent verification remain required. Hosted execution is unverified.

## December 3 focused independent re-review

- Worktree candidate `feature/part3a-frontend` at base `cad97e4`. Both final fingerprints matched all current listed paths, 114 backend and 235 browser. Reused the canonical **259-pass** backend and **13-pass** browser logs. Rechecked offline input IDs and OpenAPI drift. All **24** focused tests in five frontend test files passed. The full frontend **135-pass** run records **90.30% lines** and **81.59% branches**. The unchanged thresholds and representative tests support meaningful coverage.
- The [focused re-review](final-re-review.md) closes or records the precise residual for all 14 original findings. The primary contract blocker is the unbounded SPA reads for ticket history, complaint revisions, transcript segments, review actions and issue choices, and ticket-linked complaints. The proposed additive contract keeps existing wire behavior and introduces bounded typed reads and explicit compact workspace opt-outs, with cursor, scope, redaction and audit tests.
- The receiving tab currently clears auth before its registered media cleanup, leaving its grant until the TTL bound. A final Retry-After can also be lost when upload reconciliation exhausts its polling attempts. The report lists the required corrections, the persisted evidence and role matrices, representative plans, OpenAPI follow-up, and visual evidence needed before local acceptance.
- **Hosted CI execution and external runner provisioning are explicitly deferred to Part 3C and remain unverified.** Preserve both CI workflows and all local quality checks. Canonical offline and local CI-equivalent verification remain mandatory. No remote, push, external provisioning or project disclosure.
- Next action is to settle the additive API contract and finish the bounded reads and targeted local corrections. Verify the amended candidate before explicit user acceptance. This re-review made no application changes or commits and used no downloads, paid calls or model runs. Part 3B remains pending.

## December 3, 2026 amendment

- **CR-08 / CR-07.** Added the six typed history and collection operations in the [API contract map](api-contract-map.md#additive-history-paging). PostgreSQL keyset queries limit reads to one page plus a continuation row. Parent lookups, current authorization and child rows use a single transaction snapshot per request. The SPA now reads these pages and compact workspaces, seeks an exact selected-run evidence segment and keeps unsent review selections by source segment ID.
- **CR-05.** Sign-out broadcasts are scoped to the current Keycloak issuer, subject and session. Both senders and receivers run a bounded revocation callback with the captured bearer, release playback immediately and evict protected UI data. Redis grant identity also includes the verified session ID when present. PostgreSQL still checks current access on every audio range request. The token-bound grant expiry covers interrupted cleanup.
- **CR-03.** Reconciliation keeps the last server retry deadline for the current upload operation in memory. An explicit retry waits only the remaining time. Cancellation aborts the wait without releasing the durable upload identity or resetting that deadline.
- **Verification.** The amended canonical builds, browser suite and frontend gates passed. Playwright recorded 18 tests and the frontend suite recorded 139 tests at 91.36% line and 82.98% branch coverage. The complete backend gate passed all 262 tests with 88.07% lines, 70.65% branches and all five critical line groups above 90%. The final report records all A01–A14 outcomes, candidate and runtime fingerprints, actual 200% browser zoom, and query-plan evidence. Reused the pinned local images, uv cache, npm tree and Chromium, with zero new acquisitions, model executions or paid attempts. [Final verification](final-verification-report.md) · [Independent re-review](final-re-review.md)
- **Release.** Hosted CI and external runner provisioning move to Part 3C. The existing workflows and all mandatory local checks remain in scope. The user confirmed final independent local acceptance on December 3, 2026 and authorized the local release commit and annotated tag `v0.3.0-part3a`. The accepted candidate is ready for the Part 3B handoff. Implementation of Part 3B awaits separate authorization.

## December 3, 2026 · Independent acceptance of the amended local candidate

- **PART 3A — LOCAL ACCEPTANCE PASSED.** Verified all three remaining corrections on the actual candidate, including legacy history parity with six additive bounded reads, live revocation of both same-session media grants, and preservation of the final 429/503 deadline through manual recheck and cancellation. The [updated independent review](final-re-review.md#december-3-2026--independent-review-of-the-amended-candidate) supersedes the earlier open dispositions.
- Both amended manifests exactly matched the current worktree (117 backend paths and 242 browser paths). Reused the canonical **262 backend**, **139 frontend**, and **18 browser** passes. Independently passed OpenAPI drift, 4 schema/bootstrap tests and 5 focused logout, player and cooldown tests. The 20 other tests in those three frontend files were excluded by the focused name filter only. Backend/frontend coverage and canonical offline build verification remained valid. All A01–A14 local technical gates passed.
- **HOSTED CI — DEFERRED TO PART 3C.** Hosted execution and remote runner provisioning are unverified and out of Part 3A scope. The existing CI configurations and mandatory local gates remain in force.
- No application files or commits changed during independent review. No downloads, model runs, paid requests, push, tag or Part 3B activity. The amended candidate awaits explicit user release acceptance before any tag.

## December 3, 2026 · Call summary follow-up

- Implemented the [approved follow-up](implementation-plan.md#approved-call-summary-follow-up). New real runs persist original-transcript call highlights from the same GapGPT response as complaint extraction, even when the complaint list is empty. The selected-run predictions endpoint and Persian call page expose distinct summary outcomes. The isolated fixture digest and customer export restrictions remain active.
- The canonical isolated stack passed one browser upload and one durable live test on the same job. The summary survived reload and was visually checked at 1440×900 and 390×844. Taraneh, Mizan NF4 and GapGPT ran against the approved synthetic fixture. One new paid reservation succeeded, and no new images, dependencies or model assets were acquired. [Live API ledger](../part2/08-progress-and-handoff.md#live-api-budget-ledger)
- Final follow-up evidence includes 18 offline browser passes, 143 frontend passes, the passing backend coverage gate, and matching application manifests. The exact backend pytest totals were unavailable after resumption. [Verification report](final-verification-report.md#december-3-2026--call-summary-follow-up)

## December 5, 2026 · Summary for uploaded recordings

- The requested workflow extends live GapGPT from one approved synthetic fixture to uploaded recordings. The current development text worker withholds transcript export before HTTP. Approval for user-supplied test recordings needs an explicit scope. Customer recordings also require organizational authorization and an approved data-handling policy before any transcript export.
- After local transcription commits, the existing workflow dispatches GapGPT extraction on the text queue and Mizan classification on the routing queue independently. The summary stage uses the validated extraction response. The selected-run predictions endpoint and the call detail already expose the persisted summary. The isolated test GPU lock conflict occurred during startup of a second local runner. A standalone live test passed while the existing runner stayed up. [Live API budget ledger](../part2/08-progress-and-handoff.md#live-api-budget-ledger)
- The user confirmed company authorization to export full customer transcripts without reduction for every upload and removed the cumulative paid-request budget cap. This changes the approved Part 2 minimization policy. The user subsequently confirmed the retention review and directed implementation of the [revised plan](implementation-plan.md#approved-gapgpt-summaries-for-all-uploads).
- Added the operational binding to upload and reprocessing, and deployed image `sha256:22f1dd31f2870a35f1e934d5763875d3550f6baae91fd24da1f4523e6450b132` with `compose.gapgpt-customer.yaml` to `support-real-local`. The rollout reused the existing local image and the running GPU supervisor. Workers and API became healthy, and the proxy completed a TLS connection to the provider. The API has the policy flag and no provider secret. Only the text worker receives the credential. Old runs retain their recorded outcomes.
- The targeted durable PostgreSQL suite passed 7 tests. It exercised full synthetic transcript export, response reuse without another send, and a persisted summary while classification remained running. The E15 check passed. The host offline suite passed 184 tests, the frontend passed 143 tests with 91.41% line and 83.14% branch coverage on the lower-concurrency rerun, and Ruff, mypy, TypeScript, lint, formatting and OpenAPI drift passed. The first frontend run reported six timeout or loading-state failures with the default concurrency.
- The live operational browser upload passed using the approved synthetic fixture and the running GPU supervisor. Three Persian highlights were visible on desktop and after mobile reload. GapGPT returned HTTP 200 in 24.384 s with one durable reservation and result. PostgreSQL observed classification and extraction both `RUNNING` during dispatch. Two earlier isolated launcher attempts returned HTTP 503 at upload registration before any processing job was created. Starting both Redis admission and the S3 proxy restored registration. [Live browser log](../../artifacts/gapgpt-customer-live-complete.Pnsjbo.log)
- The complete canonical offline backend run passed 271 tests with 88.73% line and 72.09% branch coverage. All critical line coverage groups passed. The local edge remained ready after isolated test teardown. [Verification report](final-verification-report.md#december-5-2026--customer-transcript-summarization)
