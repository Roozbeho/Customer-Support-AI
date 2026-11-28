# Independent Part 1 code review

Date: 2026-11-28

**Verdict: changes required.** A missing classifier score can cause an automatic ticket, and the required isolated live verification did not run. This review does not establish that untested paths are free of defects.

## Findings

### CR-01 — High — Missing classification score can authorize automatic routing

**Locations:** `src/support_ai/catalog.py:103`, `src/support_ai/providers.py:112`, `src/support_ai/pipeline.py:83`, `src/support_ai/pipeline.py:104`, `src/support_ai/ticket_effects.py:245`.

**Expected:** An automatically routed complaint has an affirmative, policy-valid classifier score for its proposed department; absent or incompatible decision data enters review or fails validation.

**Actual:** The policy API accepts threshold `0`. A complaint decision with an empty score list is valid and `matches_policy()` succeeds vacuously. Routing substitutes `0.0` for the missing department, and `score < threshold` is false. With valid evidence and an active department, `apply_route` creates an issue and ticket. This bypasses the intended classifier/evidence agreement. It requires a zero-threshold policy and a decision with no applicable score; the current built-in mock normally emits a score, but the provider interface explicitly supports substitution.

**Reproduction:** Construct `Policy(version=..., codes=('logistics',), threshold=0)`, the mock `single_logistics` transcript and extraction, and a `Decision(outcome=Outcome.COMPLAINT, scores=(), ...)` with matching IDs; call `_routing(..., run_number=1, scenario='single_logistics')`. The executed local reproduction printed `proposal: logistics 0.0 None`: there is no review reason.

**Fix and regression:** Require an explicit score for the proposed department before comparing it to the threshold; validate that complaint decisions contain appropriate score data, including explicit/categorical semantics. Add contract and end-to-end tests for empty and missing department scores at threshold zero and positive thresholds, asserting review or failure and no ticket.

### CR-02 — Medium — Summary validation accepts ungrounded prose

**Locations:** `src/support_ai/providers.py:180`, `src/support_ai/providers.py:191`, `src/support_ai/pipeline.py:219`, `src/support_ai/pipeline.py:364`.

**Expected:** A summary claimed as evidence-backed has at least one valid source reference for its complaint, or is withheld/marked ungrounded and handled for review.

**Actual:** `SummaryItem.evidence` permits an empty tuple, and empty-set subset and `all()` checks succeed. Arbitrary prose with no evidence therefore passes `valid_for` and is persisted with the complaint revision. The mock explicitly emits empty summary evidence for invalid extraction references, so this is not merely an unreachable type. Source validation separately prevents an invalid complaint from being automatically ticketed, but an ungrounded summary can still be presented as part of its review. No semantic proof follows merely from a nonempty reference; that remains a separate future evaluation problem.

**Reproduction:** Construct a valid transcript, extraction and evidence reference, then `SummaryItem(extraction_id=..., text='Unsupported invented statement', evidence=())`. The executed local call to `summary.valid_for(transcript, extraction)` returned `True`.

**Fix and regression:** Require nonempty valid original evidence for any published summary; explicitly omit or mark ungrounded summaries for unsafe candidates while allowing valid sibling complaints to proceed. Add tests for empty evidence, foreign references, and mixed valid/invalid candidates, including the review response.

### CR-03 — Medium — Original transcript text and evidence segments can contradict one another

**Locations:** `src/support_ai/providers.py:65`, `src/support_ai/providers.py:76`, `src/support_ai/pipeline.py:185`, `src/support_ai/pipeline.py:317`.

**Expected:** The immutable original transcript supplied to classification and the segment text used as evidence describe the same source, under a defined concatenation/offset contract, or any discrepancy is rejected.

**Actual:** `Transcript.check_segments` verifies IDs, start ordering and bounds, but does not relate `full_text` to segments. The ASR result is persisted and passed downstream after only identity validation. A substituted provider can therefore send one text for classification and unrelated segment text for extraction and routing, defeating provenance and branch alignment. Built-in fixtures currently construct consistent text; this is a contract and future adapter integration defect, not proof that current synthetic fixtures produce contradictory transcripts.

**Reproduction:** Construct `Transcript(full_text='Contradictory classifier input', segments=(Segment(text='Actual evidence', ...),), ...)`. The executed constructor accepted both values.

**Fix and regression:** Define and enforce a deterministic text/segment relationship or use a single authoritative representation with explicit segment offsets. Reject inconsistent provider output before persistence. Test contradictory text, valid multi-segment boundaries and Unicode offsets, and verify no downstream branch is scheduled after invalid ASR output.

## Verification and scope

- Inspected the tracked diff and the implemented API, authentication, schema and migrations, ingestion/storage, worker state machine, broker/outbox, routing/review implementation, deployment configuration and tests against the repository requirements. The classification and extraction branches are scheduled from the original transcript; summary prose is not passed into `_routing` or the classifier. This inspection does not prove correctness of all race or authorization paths.
- `.venv/bin/pytest -q`: **62 passed, 72 skipped in 5.05 seconds**. The skipped cases require the dedicated live Compose project; these are not passes.
- `.venv/bin/ruff check .`, `.venv/bin/ruff format --check .`, `.venv/bin/mypy`: all passed (96 files formatted, 34 source files type checked).
- `sg docker -c 'PATH="$PWD/.venv/bin:$PATH" make verify UV=/tmp/support-review-uv COMPOSE=docker-compose'`: **failed**, exit 2. The pinned uv executable was copied from the locally cached official image into `/tmp`; the project created isolated identity `support-test-1b3383290870ce9d`. Docker BuildKit received HTTP 403 fetching the pinned Python base image manifest from Docker Hub. The stack and live tests did not start; coverage could not be collected. The command's log is `/tmp/support-review-verify.log`. The initial attempt without an available `uv` failed earlier with `uv: No such file or directory`.
- Small standalone Python probes using `.venv/bin/python` reproduced CR-01 through CR-03 without modifying application source or external data.

The mandatory live PostgreSQL, SeaweedFS, RabbitMQ/Celery, Redis, Keycloak and Nginx, clean-install, resilience, storage qualification and coverage gates remain **unverified in this review**. Previous progress and coverage claims were not independently reproduced. Hosted CI is also unverified. Rerun `make verify` with access to the pinned registries in a fresh isolated project after fixes, then run focused regression tests for each finding. Existing uncommitted work was preserved.
