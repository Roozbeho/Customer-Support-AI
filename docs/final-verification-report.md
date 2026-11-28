# Part 1 final verification

**Post-review local verification passed. Overall sign-off remains pending hosted CI.** The clean functional, resilience and coverage gates passed. Hosted CI remains unverified because the workspace has no Git remote.

Approved baseline `32a8266af134ecfd1a08183842106a134626ff1d`. The November 27–28 verification used locked Python 3.12.16 and uv 0.13.10, Docker 29.6.0 and standalone Compose 2.22.0. Isolated projects used synthetic identities, recordings and credentials. The approved SeaweedFS 4.55 replacement passed storage qualification.

| Gate | Observed evidence |
|---|---|
| Local unit, API, provider contract and OIDC regression | 59 passed |
| Catalog, storage, registration and broker | M5–M7 focused and live regressions passed |
| Live worker recovery | M8 passed eight cases, including stale leases, prefork loss, hard timeout and PostgreSQL interruption |
| Parallel model pipeline | M10 passed ten cases, including original transcript retention and routing invariance under summary edits |
| Tickets and reviews | M11 passed thirteen focused cases plus a correction case. Live regression passed eighteen |
| Security and observability | Fourteen security and ten live infrastructure, API and identity regression cases passed |
| Clean smoke E15 | One authenticated upload routed to a logistics ticket on a new Compose project |
| Resilience and E2E | Thirteen resilience cases and nineteen E2E cases passed. E01–E15 have live evidence |
| Ruff and strict mypy | Passed after the final review fixes |
| Full instrumented regression and coverage | 134 passed in 655.54 seconds with no failures or skips. Application coverage was 91.93% lines and 73.81% branches |
| Hosted CI | Workflow configured. No Git remote or hosted run is available in this workspace |

The four-principal E05 burst used 4,044-byte WAVs. The final M13 run recorded 293–2,325 ms acceptance, 553–1,085 ms durable job duration and zero duplicate effects. Two uploads retried once after admission control returned 503. API container memory snapshots were 110.8 MiB before and 111.4 MiB after the burst. The M6 parser probe measured a 4 MiB spool peak for two 2 MiB streams. These measurements describe the synthetic workload.

## Findings under final review

- **QA-01, medium.** The authorized transcript response lacked segment coordinates, so a manager could not construct an evidence correction through the API. The review test reproduced the missing field. The response supplies the original segments. The regression sourced its correction through HTTP and passed.
- **QA-02, medium.** The last-administrator test assumed the synthetic reviewer had already been assigned the administrator role or had no local record. The burst left it with a support manager role. The test temporarily grants the role, then restores the preexisting role. The regression passed.

Run `make setup verify` for the instrumented live gate, or `make clean-gate` for the acceptance suites. Commands, fault evidence and follow-up results are recorded in the [implementation progress](implementation-progress.md). Production inputs and policies are tracked in the [input register](user-inputs-required.md). The [Part 2 guide](part2-integration-guide.md) describes the provider interfaces and provenance contract.

## Final coverage

| Scope | Line coverage | Branch coverage |
|---|---:|---:|
| Application | 91.93% | 73.81% |
| Authentication | 92.03% | 75.81% |
| Routing | 91.94% | 79.58% |
| Workflow state | 94.98% | 75.76% |
| Idempotency | 91.34% | 72.50% |
| Outbox | 98.73% | 91.67% |

The pre-review clean run of `make verify COMPOSE=docker-compose` exited 0, including Ruff lint, format verification, strict mypy, image build, migration, seeding, authenticated smoke, the full suite and all line coverage thresholds. The terminal report is in `artifacts/m14-verify-final.log`; the per-file results are in `artifacts/support-test-c99753d654692bea/coverage.json`. Remaining branch gaps include alternate identity and scope cases, command rejection paths, and error handling in storage and worker processes. The implementation progress log records the earlier failed measurements and the coverage collector corrections.

## Independent review remediation

**Post-review local verification passed. Hosted CI remains unverified.** The clean `make verify COMPOSE=docker-compose` run exited 0 on project `support-test-8e200fb8c6a3a8e0`. The smoke passed in 19.59 seconds and the full suite passed 143 tests in 663.40 seconds, with zero failures and skips. The suite exercised E01–E15, live service faults, concurrent commands and branch completion, unit and provider contracts, API and security cases, and all four new live regressions. The earlier independent runner's Docker Hub HTTP 403 was avoided locally by using the same pinned library image digests through the public mirror and the previously verified Keycloak image.

| Finding | Verified correction |
|---|---|
| CR-01 | A complaint needs scored output or an explicit review-required decision. At thresholds zero and 0.8, empty scores failed classification and missing department scores created a review with no ticket. |
| CR-02 | Summary items require nonempty original evidence. A mixed extraction retained the grounded summary and ticket for its valid candidate. The unsafe sibling had no stored summary or exposed evidence and remained in review. |
| CR-03 | Original full text must equal the ordered segment texts joined with U+0020. The live contradictory ASR case failed before any transcript row or text stage dispatch. |

Post-review coverage was 92.08% on application lines and 74.14% on branches. Critical line coverage was 92.03% for authentication, 92.59% for routing, 94.98% for workflow state, 91.34% for idempotency, and 98.73% for outbox. All required line thresholds passed. Ruff and strict mypy passed. See `artifacts/cr-verify.log`, `artifacts/cr-test-first.log`, `artifacts/cr-local.log`, and `artifacts/support-test-8e200fb8c6a3a8e0/coverage.json`. The repository has no configured remote, so hosted CI and overall sign-off remain pending.
