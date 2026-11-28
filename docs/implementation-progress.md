# Implementation progress log

**Approved baseline** `32a8266af134ecfd1a08183842106a134626ff1d` (November 27, 2026).

| Stage | Status | Evidence / report |
|---|---|---|
| 0 Planning | Verified | Explicit approval and Docker/Compose access recorded below. |
| 1 Bootstrap | Verified | 21 focused and 21 regression tests passed. Live Uvicorn and locked package audit passed. |
| 2 Infrastructure | Verified | Application image built. Six live M2 tests passed within the 27-test regression run. |
| 3 Database | Verified | Empty upgrade, guarded downgrade and re-upgrade, four live M3 tests and a 30-test regression run. |
| 4 Auth/RBAC | Verified | 13 focused tests and 44 regression tests passed, including live Keycloak signing-key rotation. |
| 5 Customers/departments | Verified | Four live M5 cases passed across focused runs. The unfiltered regression passed 47 tests. |
| 6 Storage/upload | Verified | Nine focused tests and 57 regression tests passed. Additional real post-PUT database fault probe passed. |
| 7 State/outbox/broker | Verified | Seven focused tests, 64 full regression tests, and a restricted publisher service smoke test passed. |
| 8 Workers/recovery | Verified | Eight live worker cases passed, with prefork, fault recovery and retry/cancel evidence. |
| 9 Mock AI contracts | Verified | 23 contract tests and 61 non-live regression tests passed. |
| 10 Parallel pipeline | Verified | Ten live pipeline cases and 58 local regression tests passed. |
| 11 Tickets/reviews | Verified | 13 live cases, a correction/rejection case, and 59 local regression tests passed. |
| 12 Observability/security | Verified | 14 security and 10 live infrastructure and identity regression cases passed. |
| 13 E2E/resilience | Verified | Clean smoke, 13 resilience cases and 19 end-to-end cases passed. |
| 14 Final QA | Verified locally | 134 tests, all coverage targets and clean smoke passed. Hosted CI unobserved. |

## Append one entry per verification attempt or milestone

```text
Date / environment / repository revision:
Stage and approved plan revision:
Implementation status:
Files created or modified:
Architecture decisions / deviations:
Commands executed (exact):
Exit codes and relevant evidence paths:
Tests executed (scope):
Passed / failed / skipped counts:
Skipped reasons:
Coverage (if measured):
Infrastructure used (real or mocked):
Problems discovered and root causes:
Corrections applied:
Regression tests added / rerun:
Acceptance criteria results:
Remaining limitations / blockers:
Next safe action:
Stage acceptance: Verified / Failed / Blocked / Partially verified
```

Allowed evidence labels: implemented, statically verified, unit-tested, integration-tested, end-to-end tested, unverified due to environment limitation. Do not report fabricated results or treat an unexecuted check as passed. A required failed gate blocks dependent work. When resuming, inspect current code and git status, read the last verified entry and rerun the relevant checks. Keep real secrets and personal data out of logs and documentation.

## M0 — November 27, 2026

The user explicitly approved the saved architecture and all Part 1 implementation milestones. `git status --short` was empty at baseline `32a8266`. No Git remote is configured.

Direct `docker info` failed (stale supplementary group in this process). `getent group docker` showed existing membership, and `sg docker -c "docker info --format '{{.ServerVersion}}'"` succeeded with server 29.6.0. `docker-compose version` reported standalone v2.22.0. The CLI Compose plugin was absent. There were no running containers at the initial probe. Live tests will use a dedicated Compose project. M0 verified.

## M1 — November 27, 2026

Ubuntu 24.04.4 (Linux amd64), baseline `32a8266` plus working-tree changes. Implemented `src/support_ai`, `pyproject.toml`, `uv.lock`, `.env.example`, `Makefile` and the M1 unit/API suites. Configuration uses `SUPPORT_AI_` to isolate the application's settings from host environment variables. Readiness returns a safe 503 pending the database and schema checks.

- `python3 -m pip install --target /tmp/support-ai-tools uv==0.13.10`, `uv python install 3.12.16`, and `uv lock` exited 0. Resolved 68 packages with metadata warnings about trailing commas in upstream compatibility specifiers. Locked sync installed 67 packages and all 17 explicitly probed runtime modules imported.
- Initial typecheck failed on the Starlette exception header mapping. Changed the safe error constructor to accept a read-only mapping. Initial tests had 4 failures and 14 passes because of inherited host `DEBUG`. After prefixing settings, 3 failed and 18 passed due to capture level and SOCKS proxy inheritance in tests. Set the app logger capture level and disabled proxy inheritance in the loopback probe. Replaced deprecated Starlette TestClient transport with HTTPX ASGITransport and explicit lifespan.
- `make setup lint format-check typecheck`, `make test PYTEST_ARGS='-m m01'` and `make test` all exited 0 after fixes. M1 and unfiltered regression runs each reported 21 passed, 0 failed, 0 skipped. The live subprocess probe checked structured startup/request/shutdown logs, OpenAPI, invalid startup exit 2, and redaction for malformed URLs and JSON environment settings.
- `uv audit --locked` exited 0 and reported no known vulnerabilities or adverse project statuses in the 67 checked packages at execution time. Compose images remain subject to M2 verification.

M1 verified. Proceed to M2.

## M2 — November 27, 2026

Implemented `compose.yaml`, the non-root application image, separate Nginx edge and S3 configurations, and isolated database, identity and storage bootstrap under `deploy/`. Added M2 tests in `tests/integration/`. Compose v2.22.0 configuration validation exited 0. All test operations used generated project `support-test-0963c401e244` and loopback edge port 58651. PostgreSQL 16.16, RabbitMQ 4.2.9, Redis 8.8.4, Nginx 1.30.8 and SeaweedFS 4.55 started on the runner. Evidence files below are local ignored artifacts.

- The daemon denied Docker Hub pulls and returned 403 for Quay. Pulled the same Docker Library digests via `public.ecr.aws/docker/library`. Downloaded the exact Quay index and its amd64 manifest, config and blobs over HTTPS, verified each SHA-256 and loaded the local image as `support-m02-keycloak:26.8.2-75b5c435a83b`. See `artifacts/m02-keycloak-import.log`. A transient first connection failure followed simultaneous Compose recreation. The next startup reached PostgreSQL and reported a realm-import filename mismatch. The import destination now matches the configured realm.
- Initial application image build over plain HTTP repeatedly stalled on individual package downloads and was stopped. Retried over HTTPS, then pinned the Debian snapshot at 2026-11-26 00:00 UTC for the FFmpeg layer. See `artifacts/m02-build*.log`.
- While building the application image, a test-only Compose override ran the pinned Python base against the locally locked Python packages to exercise the live storage dependencies. The first storage run had 1 pass and 1 failure. Signed multipart upload listing was denied for maintenance because SeaweedFS requires `ListBucketMultipartUploads` at the bucket scope. Added the specific grant and reran. The second run succeeded through SDK qualification and failed immediately after a hard storage restart. The filer liveness check returned ahead of master election and volume heartbeat, and the first read timed out. Tightened the health check to require filer readiness, a master leader and the registered volume server. See `artifacts/m02-storage-probe.log`, `artifacts/m02-storage-probe-fixed.log` and `artifacts/m02-storage-system.log`.
- The write-sync rule and public access block passed repeated initialization. The same suite verified the PostgreSQL filer table, `fsync=on` and `synchronous_commit=on`. Storage qualification remains subject to the complete rerun against the application image.
- Both the SeaweedFS OCI index and the Linux amd64 manifest verified with Cosign v3.1.6 against the upstream Docker Hub publication using the exact release workflow identity. The GHCR verification command returned no matching signatures. The pulled GHCR index and the signed Docker Hub index share the same digest, and the running image reports the expected amd64 architecture and upstream commit. See `artifacts/m02-seaweed-*-signature.log`.
- `make build STACK=infra COMPOSE='docker-compose --env-file artifacts/m02.env'` exited 0 using the final Dockerfile, producing image `sha256:3f4922a644e4d5a3d30af05fbd1cd449a125ca866123866fbcde57198b1f078e`. The build now copies the pinned uv binary from its upstream container. The final container ran as UID 10001, reported ffprobe 7.1.5-0+deb13u1 and decoded a generated WAV through FFmpeg.
- `make up health STACK=infra COMPOSE='docker-compose --env-file artifacts/m02.env' EDGE_URL=http://127.0.0.1:58651` exited 0 against the built image. Logs show real Keycloak 26.8.2 startup and realm import, PostgreSQL and broker health, and successful storage bootstrap. The unfiltered suite against the built application image exited 0 with 27 passed, 0 failed, 0 skipped in 48.74 seconds, including six M2 tests. Storage kept the same SHA-256 and metadata after SIGKILL and restart. See `artifacts/m02-up-final.log`, `artifacts/m02-final-service-logs.log` and `artifacts/m02-full-final.log`.
- This gate covers one Linux amd64 application build, single-node synthetic dependencies and process failures. Power-loss and remote CI evidence are pending. Worker readiness, database schema readiness, media upload and full clean E2E are subsequent gates.

M2 verified. Proceed to M3.

## M3 — November 27, 2026

Implemented SQLAlchemy Core models, bounded sync and async session factories, four Alembic revisions, a separate migration role and schema-aware API readiness. See `docs/database-schema.md`. The initial M3 tests on the M2 stack failed as expected because there was no schema and readiness returned 503 (2 failures). An initial strict mypy run found missing generic parameters on Column helpers. Added the type parameters and corrected compound unique-constraint names before executing DDL.

Built and started a fresh project `support-test-38ec21b2d2b8` with a separate database, roles, secrets, namespaces and port 37883. `make build up STACK=infra` with that Compose env file succeeded. The API returned 503 before `make migrate` and 200 at Alembic head. The guarded test-only round trip applied all four revisions, downgraded to base with zero application tables remaining, then re-upgraded to `0004_ticketing` with 37 public tables including `alembic_version`. The round trip was run before fixtures were inserted. See `artifacts/m03-roundtrip.log`.

`make test PYTEST_ARGS='-m m03'` passed 4 live cases. PostgreSQL returned the expected FK, uniqueness, check, and privilege failures. Persian text, JSONB and UTC survived round trips, the losing concurrent source/external-ID insert rolled back, the app role could not delete audit history, and transaction sessions returned connections to the pool. Cross-call audio linkage, one active run per call, running stage fences, and unique stable-issue tickets were exercised directly. `make test` with the first three M3 cases and all previous gates passed 30 tests in 52.20 seconds. The fourth M3 case passed in the subsequent focused run. `make lint format-check typecheck` passed. See `artifacts/m03-focused-final.log`, `artifacts/m03-full.log`, and `artifacts/m03-service-logs.log`.

M3 verified for initial schema and migration behavior. Proceed to M4 identity and RBAC.

## M4 — November 27, 2026

Implemented the Keycloak verifier and cache, current PostgreSQL principal scopes, identity API and first-run synthetic administrator seed in `src/support_ai/auth.py`, `identity.py` and `seed.py`. Added authorization-code with PKCE, client-credentials, revoked local role, privilege and last-administrator tests. Actual interface and scope behavior are described in `docs/authentication.md` and `docs/authorization.md`.

Built project `support-test-cbfebc99ab0d` with loopback port 56069. `make up migrate seed STACK=infra` exited 0 with its Compose env. The first test collection ran before the verifier existed. The first execution after build passed 11 tests and failed browser login with Keycloak `cookie_not_found`. Keycloak issued secure cookies on the loopback origin. HTTPX copied its cookie jar and dropped the test policy on automatic merge. The loopback-only test now adds the cookie header through its scoped cookie jar, keeping the server's cookie flags. Two concurrent self-demotions then produced one 200 and one 409, and the surviving administrator restored the fixture.

Created a temporary operator in the isolated Keycloak project after checking its container label and stopping its only Keycloak node. The live rotation probe installed and removed a temporary RSA key, showed a different `kid` in a newly issued token, and observed the protected API accept it through Nginx after the cache refresh. The focused M4 suite exited 0 with 13 passed in 15.72 seconds. Ruff lint, format and mypy also passed. See `artifacts/m04-up-migrate-seed.log`, `artifacts/m04-login-logs.log`, `artifacts/m04-operator.log` and `artifacts/m04-focused-live.log`.

The final unfiltered regression exited 0 with 44 passed, 0 failed, 0 skipped in 65.19 seconds, including the fourth M3 test and the live M2–M4 suites. See `artifacts/m04-full.log`. M4 verified for the current identity endpoints and token controls. Future domain routes must enforce their resource scopes at their own gates. Proceed to M5.

## M5 — November 27, 2026

Implemented the customer, department and routing-policy APIs in `src/support_ai/catalog.py`. The seed creates the manual source, ten illustrative departments and immutable policy revision 1 without altering existing catalog rows or activation. See `docs/api-reference.md`. Live tests first ran against M4 and failed because the catalog routes did not exist.

Built fresh project `support-test-f863981271c7` on port 34011. Ran `make up migrate seed STACK=infra` and `make seed` again using the project's Compose env and isolated operator override. Both exited 0. The focused M5 suite passed 3 tests in 10.79 seconds. It verified Persian metadata, compound cursor pagination and filter binding, archiving, stale writes, equivalent and conflicting idempotency, scoped department list/detail, and the preservation of catalog edits and immutable policy history across repeated seed. Policy creation and activation reject inactive candidate departments. A fourth M5 test made concurrent edits with the same expected version and observed exactly one 200, one 409, and the matching durable winner. An initial edit-test selection mistakenly used the test name as a marker and selected zero cases. Reran with `-m m05 -k concurrent_edit`, which passed.

The full regression exited 0 with 47 passed, 0 failed, 0 skipped in 75.17 seconds. The additional concurrency case passed separately in 1.41 seconds. Ruff lint, format and mypy passed. See `artifacts/m05-{first-tests,up-migrate-seed,focused,full,concurrent-edit-rerun,service-logs}.log`. The later routing transaction remains responsible for checking live activity before ticket effects. M5 verified. Proceed to M6.

## M6 — November 27, 2026

Implemented bounded multipart parsing, FFmpeg inspection, private S3 read/write verification, protected range reads and retention-safe storage operations in `media.py`, `persistence/storage.py`, `recordings.py` and `storage_ops.py`. Added a 72 MiB API tmpfs and file-backed reader credentials. See `docs/object-storage.md`.

Built and restarted the application for the isolated M5 project with a file-backed synthetic reader credential. The first focused run passed seven tests and failed one because both FastAPI and edge Nginx supplied `X-Content-Type-Options`. The edge now emits a single canonical header. The final focused run passed nine cases in 14.53 seconds. The pinned image validated WAV PCM, MP3, Ogg Opus/Vorbis, FLAC and AAC in M4A, rejected malformed framing and spoofed MIME, and served authentic byte ranges. Two simultaneous 2 MiB parser streams used 4,194,304 temporary bytes. Linux peak RSS for that synthetic subprocess increased from 48,016 to 49,368 KiB.

Live SeaweedFS and PostgreSQL probes verified write/readback, expiry fencing, a late write after a deleted tombstone, chunked inventory reporting, denied credentials without marking an object missing, a real PostgreSQL error after a replacement PUT, and retention of generation 1 until successful restore. The standalone database fault probe initially expected a wrapped SQLAlchemy exception, but the raw psycopg exception crossed the test event hook. Corrected the assertion and verified SQLSTATE 22012, persisted rollback, later cleanup and digest-preserving restoration. A delayed stale probe could not overwrite generation 2. Scoped app reads checked complete and single-range responses, and rejected multi-range access.

The unfiltered suite passed 57 tests with no failures or skips in 100.26 seconds, and the expanded post-PUT failure case passed in a subsequent focused rerun. Ruff, format and mypy passed. See `artifacts/m06-{up,focused,focused-final,full,postput-failure-fixed,service-logs}.log`. The public authenticated upload, rate admission, and durable registration are the M7 gate. M6 verified.

## M7 — November 27, 2026

Implemented authenticated multipart registration, Redis admission, file-backed upload credentials, immutable capacity-checked reservations, lifetime replay bindings, and atomic acceptance in `registration.py`. Added versioned stage envelopes, declared RabbitMQ quorum topology and restricted publisher in `events.py`, `broker.py` and `publisher.py`. The first focused tests against M6 failed because public registration did not exist. The final build used the locked dependency cache mount and passed lint, format and mypy.

Live `make test PYTEST_ARGS='-m m07'` passed seven cases in 35.46 seconds. PostgreSQL and SeaweedFS showed the durable original, job, stage and outbox at 202. Equivalent and concurrent uploads converged, while conflicting input and checksum-only duplicates followed their distinct semantics. The suite observed receipt during a real broker stop and eventual confirmed delivery after restart. A mandatory return and quorum overflow NACK were rejected. A controlled process exit after broker confirm left its claim in PostgreSQL, and recovery published the same event ID and advanced its attempt count. A temporary test-only PostgreSQL trigger forced finalization rollback with no logical recording, job or outbox committed. The retained reservation was available for bounded storage reconciliation.

The full regression passed 64 tests with no failures or skips in 124.78 seconds. A separate real publisher-service smoke test confirmed a fresh accepted call using the restricted broker login. An initial shell wrapper used Bash's `source` in the `sg` shell and exited 127. Reran with POSIX `.` successfully. See `artifacts/m07-{up-final,focused-final,full,publisher-service-final}.log`. Worker execution starts in M8. M7 verified.

## M8 — November 27, 2026

Added prefork Celery worker services, PostgreSQL claims and attempt history, heartbeat and expiry fences, unclaimed-delivery reconciliation, private quarantine handling, job reads, cancellation and authorized retry. The first live validation case passed. The next run passed one case and failed two. The minimal image lacked a standalone `kill` binary, so the test left its child sleeping and delayed the retry case. The test now uses the container shell's built-in. The subsequent run passed four cases and failed the unclaimed rearm check because the live consumer could claim the fixture before its timestamp was set. That test now stops the publisher, maintenance and audio worker before preparation. The expanded gate also covers hard deadlines, rejection without payload logging, and a real PostgreSQL interruption. See `artifacts/m08-{focused-final,resume,resume-build,resume-gate}.log`. The current gate is in progress.

The expanded live run passed seven of eight worker cases in 140.35 seconds. It verified hard and soft deadlines, quarantine redaction, a commit followed by ACK loss, and PostgreSQL interruption and recovery. The remaining case failed before its fixture was registered because Keycloak reused a closed PostgreSQL connection after the blackout. The harness now prepares the unclaimed case first and restarts and waits for Keycloak after the interruption. The replacement run also probes startup of both text children and the routing child.

The rebuilt isolated stack ran `make test PYTEST_ARGS='-m m08 --tb=short'` through `artifacts/run-m08.sh`. All eight cases passed in 168.34 seconds, including startup of the audio, text and routing pools. The earlier unit/API regression passed 27 tests. The added unit guard rejects fault mode outside the isolated test environment. Ruff lint, format verification and strict mypy passed. See `artifacts/m08-resume-gate-rerun.log`. M8 verified.

The complementary M8 live regression used `--ignore=tests/integration/test_worker.py` to avoid rerunning the completed fault gate. All 65 remaining cases passed in 118.89 seconds.

## M9 — November 27, 2026

Added typed ASR, decision, extraction and summary protocols, immutable original transcript input, versioned provenance, original-audio coordinates and Unicode code-point spans in `src/support_ai/providers.py`. The registry permits substituting one provider independently. Fifteen deterministic Persian scenarios distinguish outcome and score semantics, review evidence, transient faults and permanent invalid output. The preimplementation test collection failed on the missing module. A follow-up test found that a forged summary could reuse an invalid extraction reference. Summary validation now checks original-transcript coordinates in addition to extraction membership.

`make test-contract` and `make test PYTEST_ARGS='-m m09'` both passed 23 cases. The unit, API, security and contract regression passed 61. Ruff lint and format checks and strict mypy passed. Provider orchestration and live branch coordination are M10. M9 verified.

## M10 — November 27, 2026

Implemented independent model execution over an immutable original transcript, PostgreSQL-owned fan-out and join, separate aggregation, alignment and validation artifacts, and outcome projection in the fenced completion transaction. The preimplementation gate failed against the M8 image because no provider stages ran. The first rebuilt gate timed out because M8 fault delays also triggered for new stage generations. Restricted those faults to audio validation.

The next isolated run passed nine live cases in 62.30 seconds (`artifacts/m10-live-rerun.log`). It exercised both completion orders, a delayed summary, transient branch and summary retries, permanent provider failure, an empty extraction, and recovery after killing the real text worker. A final rebuild adds an explicit comparison between calls with matching input evidence and different generated summary text. That gate is running in `artifacts/m10-wording-gate.log`.

The first summary comparison failed in its inspection SQL because PostgreSQL parsed the JSON subtraction operand as an integer. The other nine cases passed in that run. Corrected the probe with explicit parentheses and a text operand. The replacement gate also checks that the classify and extract attempt intervals overlap in both completion orders. The local regression (`tests/unit tests/security tests/api/test_bootstrap.py tests/contract`) passed 58 tests in 2.44 seconds, and the provider contract regression passed 23.

The corrected M10 live gate exited 0 with 10 passed and no failures or skips in 61.26 seconds. Both branch orders included overlapping attempt intervals. Changing summary wording left classifier and routing decision data identical. Inspected `artifacts/m10-service-logs.log` for the expected retry and permanent-failure events. See `artifacts/m10-wording-fixed.log` and `artifacts/m10-nonlive-regression.log`. M10 verified.

## M11 — November 27, 2026

The live gate exercises durable ticket and review counts, active assignments, scoped evidence, concurrent closing commands and stable ticket identity across versioned reprocessing.

The test-first M11 run observed zero complaint and ticket rows for the logistics call on the M10 image. The M11 application build passed its initial nine live cases in 37.79 seconds (`artifacts/m11-live.log`). The expanded gate adds a mixed safe/unsafe extraction, live department deactivation before routing, low-confidence review history, and reviewer and employee role checks. The local regression initially failed on the newly introduced mixed fixture because the provider contract probe assumed that all references in every scenario except `invalid_evidence` were valid. Updated the assertion to require exactly one valid and one invalid complaint in the mixed fixture and validate summary references.

The expanded M11 gate exited 0 with 13 passing tests, no failures or skips, in 54.59 seconds. The corrected local regression passed all 59 tests in 1.46 seconds. An additional live correction case passed and confirmed that invalid and foreign evidence cannot approve a ticket, that a source-backed correction appends a revision, and that an insufficient-information review can be rejected. The subsequent pipeline and registration regression is running in `artifacts/m11-live-regression.log`. Inspected structured API and worker outcome logs in `artifacts/m11-service-logs.log`. Ruff and strict mypy passed. M11 verified.

## M12 — November 27, 2026

The gate covers internal metrics and dependency health, Redis counter expiry and real outage, append-only sanitized audit and request correlation, bounded request handling and proxy restrictions.

The final M11 live regression passed 18 cases in 108.24 seconds, covering the correction, complete parallel pipeline, and registration/outbox regression.

The M12 test-first run against the preceding image failed because the original-transcript response lacked a private cache policy. Added private API cache controls, a capped ASGI command reader, internal dependency and Prometheus routes, and a sanitized audit list. Redis now uses a dedicated internal network with the API. Text and routing workers have no mounted S3 credentials or storage network attachment. The live rebuilt check is in progress.

The rebuilt M12 gate passed three cases in 23.43 seconds. The subsequent live `make test-security` gate included a fourth private-worker and database-permission check and passed all 14 security cases in 30.29 seconds. The infrastructure, API and identity regression passed 10 in 23.21 seconds. Validated that API audit rows cannot be updated or deleted by the runtime role, credentials and transcript text are absent from sampled logs, original evidence responses are private, and Redis outage fails upload admission while PostgreSQL reads and readiness remain available. See `artifacts/m12-{first-tests,live,security,regression,service-logs}.log`. M12 verified.

## M13 — November 27, 2026

The clean installation runs on a new project, database, realm, broker vhost, bucket, port and volumes. Acceptance includes a four-principal burst and persisted evidence across a stack restart.

The first clean-run image built successfully. Docker then exhausted its predefined subnet pool before startup (`artifacts/m13-clean-first.log`). Retired two stopped projects created by the earlier M2 and M3 checks. The Docker operation preserved named volumes. The next clean attempt revealed that the parent Make command line overrode the generated Compose flags in child Make invocations. The runner now clears inherited Make flags and explicitly passes the intended Compose command to each child. An entirely new project is validating this fix in `artifacts/m13-clean-fixed.log`.

Both fresh projects reached authenticated E15 smoke and produced one correctly scoped logistics ticket. The latest clean smoke passed in 19.54 seconds. The first subsequent resilience run passed eight cases before the stale-worker test's evidence query matched more than one generation-1 message after downstream pipeline work had already started. Restricted that probe to the audio-validation stage. The test still uses the original lease and verifies that a stale outcome cannot commit.

The revised outage case stopped SeaweedFS itself while the private gateway remained live. The request failed closed and left no logical audio or job. A first post-start write could still time out after the container reported healthy. Signed upload and readback through the unchanged API succeeded after the storage warm-up (`artifacts/m13-post-storage-recovery.log`, one test passed in 16.67 seconds). The gate now rechecks storage initialization and polls authenticated recovery using the original idempotency key. Each probe expires only the corresponding failed synthetic reservation. The assertion requires one durable call, recording and job. See `artifacts/m13-{acceptance-rerun,recovery-focused,s3-restart,storage-restart-failed,acceptance-final}.log`. The local regression passed all 59 tests.

The latest `make test-resilience` run passed all 13 selected cases in 316.85 seconds with no failures or skips. It includes live retry, stale fencing, publisher redelivery, poison quarantine, hard process timeout, database interruption, SeaweedFS recovery and retained data. `make test-e2e` is running against the same generated clean project.

The four-principal burst used 4,044-byte synthetic WAVs. Acceptance times ranged from 440.56 to 2,383.66 ms. Two uploads repeated after a 503 admission response. Durable job durations ranged from 1,095 to 1,275 ms, and the first worker claim took 141 to 214 ms. Edge liveness probes took 3.19 to 8.58 ms. Docker reported 107.3 MiB before and 107.8 MiB after the burst, which are snapshots. The database showed four distinct jobs and one recording, issue ticket and synthetic notification per business identity, with zero duplicate effects. The separate M6 spool test measured a 4,194,304-byte peak for two 2 MiB parser streams. See the `mock_burst` entry in `artifacts/m13-acceptance-final.log`.

The first E2E run reached seven passing cases, including the four-principal burst. Its branch-order probe failed because the classifier sometimes finished before the second worker acquired its lease. Kept the overlap requirement and added controlled per-branch delays in the isolated test profile. Added a second live check that holds the job row lock until both worker completions are waiting, then requires one routing outbox event. The latest E2E rerun is in `artifacts/m13-e2e-fixed.log`.

The final E2E rerun exited 0 with 19 passing tests and no failures or skips in 212.21 seconds. PostgreSQL showed both worker completions waiting for the same job lock, and one routing outbox event after release. The repeated four-principal burst again produced zero duplicate effects. All acceptance scenarios E01–E15 have live evidence across clean smoke, resilience and the E2E runs. See `artifacts/m13-e2e-fixed.log` and `artifacts/m13-acceptance-final.log`. M13 verified.

## M14 — November 27, 2026

Reviewing the implemented APIs and operational tests against Prompts 04 and 05. The full regression will measure coverage in host pytest and live application processes on a new isolated stack.

On November 28 the review reproduced two failures on the M13 image. The manager transcript API omitted segment coordinates needed to correct an invalid proposal, and the last-admin test did not accommodate a reviewer previously provisioned by the burst. The transcript response now includes the immutable source segments. The identity fixture grants and restores the initial role for its concurrency check. Ruff and strict mypy passed. The fresh instrumented gate is running in `artifacts/m14-verify.log`.

Both corrected QA cases passed on the rebuilt prior project in 19.99 seconds. The new instrumented project passed authenticated smoke and collected 132 cases for the full suite. Coverage files from the live containers are present. The pinned GitHub workflow invokes the same locked verification target. Hosted execution is unobserved because the workspace has no Git remote.

The full clean instrumented run passed 132 tests without skips in 592.91 seconds. Its coverage gate returned 1 at 83.67% application lines and 54.01% branches. Critical line results were 83.67% auth, 80.00% routing, 79.15% workflow, 64.30% idempotency and 98.73% outbox. The report omitted several live command paths exercised after the last API restart. Added an explicit coverage checkpoint before the test project shuts down. The focused instrumented regression is using the original data files and writes a separate corrected report. The added reassignment and terminal-transition case passed separately in 18.56 seconds.

Reusing the first test project uncovered a Compose cleanup issue. Its stopped profiled workers retained references to deleted network IDs. The supplemental attempt passed 13 tests and reported 24 setup errors. Its partial coverage report is excluded from acceptance. Cleanup now activates the pipeline and migration profiles when bringing down the generated project. A new clean full run with the API coverage checkpoint is in `artifacts/m14-verify-checkpoint.log`.

The second clean full run passed 133 tests without skips in 632.28 seconds. The checkpoint retained additional API coverage, but `make verify` still failed at 84.07% lines and 55.14% branches. A live preview with coverage's greenlet tracing recovered execution from SQLAlchemy's synchronous callbacks and exceeded the overall and routing targets when combined with the clean data. An instrumented supplemental run is measuring those paths, and a new administrator case verifies role validation, paginated identity reads, job error responses, and conflicting reprocessing requests.

The focused greenlet-traced regression passed 37 live tests in 333.38 seconds. Combining its executed lines with the preceding clean full dataset measured 90.39% application lines and 69.92% branches. Critical line coverage was 87.25% auth, 91.94% routing, 90.73% workflow state, 89.50% idempotency, and 98.73% outbox. Authentication and idempotency still fell short in that combined measurement. The latest clean run includes the additional test for both and uses greenlet tracing throughout. Its smoke passed in 22.45 seconds and it collected 134 tests.

The final fresh project `support-test-c99753d654692bea` passed `make verify COMPOSE=docker-compose` with exit 0. Authenticated smoke passed in 22.45 seconds, and the full instrumented suite passed 134 tests without failures or skips in 655.54 seconds. Application coverage reached 91.93% lines and 73.81% branches. Critical line coverage was 92.03% auth, 91.94% routing, 94.98% workflow state, 91.34% idempotency, and 98.73% outbox. Ruff lint, formatting and strict mypy passed. Compose cleaned up the isolated containers and networks and retained their named volumes. Evidence is in `artifacts/m14-verify-final.log` and the generated project's coverage report and service logs. M14 verified locally. Hosted CI remains unverified because the repository has no configured Git remote.

## Independent review follow-up — November 28, 2026

The independent report identified missing department scores passing a zero threshold, summary prose surviving without evidence, and contradictory transcript and segment text. The test-first contract run reproduced four failures and passed 25 tests. Implemented explicit score eligibility, grounded-only summaries that preserve unsafe candidates for review, and transcript concatenation validation. The corrected contract run passed all 29 cases. Ruff and strict mypy passed.

Added real-worker regressions for empty and omitted scores at thresholds zero and 0.8, summary withholding with a valid sibling ticket, and rejection of contradictory ASR before branch dispatch. A fresh full `make verify COMPOSE=docker-compose` is running with previously qualified pinned image sources. See `artifacts/cr-verify.log`. Post-review acceptance is pending this execution.

The post-review isolated Compose gate exited 0. The clean smoke passed in 19.59 seconds, followed by 143 passing tests in 663.40 seconds with no failures or skips. That includes the new live score, mixed-summary and contradictory-ASR cases as well as the complete E01–E15 regression. The separate local suite passed 64 tests in 2.17 seconds, including 29 provider contract cases. Application coverage reached 92.08% lines and 74.14% branches, with every critical line group above 90%. The corrected provider contract and test details are in the Part 2 guide and test plan. See `artifacts/cr-verify.log` and `artifacts/support-test-8e200fb8c6a3a8e0/coverage.json`. Hosted CI remains unverified.
