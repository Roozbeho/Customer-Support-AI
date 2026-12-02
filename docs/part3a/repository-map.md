# Part 3A · Repository and evidence map

**APPROVED — READY FOR IMPLEMENTATION**

### Recorded baseline

- Repository HEAD is `9f39f0025009037db09cc71941d1500a2fb3d180` on `master`. One worktree, no tag at HEAD, no configured remote, and no tracked modifications observed. The untracked Part 3A addendum, README, eight specifications, and prompts are supplied files to preserve. There is no existing frontend, npm manifest, or committed OpenAPI snapshot.
- `create_app().openapi()` succeeded on Python 3.12.16 and produced OpenAPI 3.1.0 with **40 documented paths**. Protected audio, custom error responses, and some dictionary projections need schema work before typed client use. Internal observability routes also exist.
- Read-only planning tests passed **35 in 1.90 s** for `test_bootstrap.py`, `test_oidc.py`, `test_settings.py`, and `test_multipart.py`. A separate current-HEAD run of `test_part2_gapgpt.py` passed **35 in 1.68 s** using local stand-ins. Both exited 0 with zero skips and the offline flags below. The independent reviewer reran the first command on the same baseline with 35 passes in 1.98 s and zero skips.
- Chromium **151.0.7922.34** launched through locally installed Playwright Core **1.62.1** and opened `about:blank`. This verifies the cached binary and its runtime libraries. Integrated browser and visual gates are pending.
- Part 1 post-review evidence records **143 passed**, zero skips, **92.08% lines / 74.14% branches**, and live infrastructure/storage qualification. Part 2 reviewed non-paid evidence records **256 passed**, zero skips, **88.45% lines / 70.97% branches**. Its E15 smoke separately selected one test. The reviewed real synthetic replay passed in **77.51 s** with actual CUDA Taraneh and nested INT4 NF4 Mizan, one persisted shared GapGPT response, and exactly one ticket after review. [Part 1 report](../final-verification-report.md) · [Part 2 report](../part2/final-verification-report.md)
- The newer Part 2 handoff and HEAD record a fourth paid attempt under a cap of 23. The cached-runtime test passed in **73.68 s**. The preceding canonical offline build failed at the pinned Debian FFmpeg layer before reservation. The older Part 2 report reflects the earlier three-attempt cap. Preserve both records and carry forward **zero Part 3A paid requests authorized**. Reuse exercised real-model evidence while its provider, run bindings, policy, fixture, and runtime inputs remain valid. Reassess affected evidence if the candidate touches those paths. Hosted CI remains unverified. [Part 2 handoff](../part2/08-progress-and-handoff.md)

```bash
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 UV_OFFLINE=1 UV_NO_SYNC=1
export PYTHONDONTWRITEBYTECODE=1
.venv/bin/pytest -q -p no:cacheprovider --require-no-skips \
  tests/api/test_bootstrap.py tests/security/test_oidc.py \
  tests/unit/test_settings.py tests/unit/test_multipart.py
.venv/bin/pytest -q -p no:cacheprovider --require-no-skips \
  tests/unit/test_part2_gapgpt.py
```

### Reuse map

| Concern | Actual source and verification |
|---|---|
| HTTP, errors, and auth | `src/support_ai/api.py:create_app`, `errors.py:ApiError`, `auth.py:OIDCVerifier/load_principal`, `identity.py:me`, and `security.py:audit_trail`. Start with `tests/api/test_bootstrap.py`, `test_live_bootstrap.py`, `tests/security/test_oidc.py`, and `tests/integration/test_identity.py`. |
| Upload, media, storage | `registration.py:register/processing_status`, `media.py:parse_upload/inspect_audio`, `recordings.py:audio/RecordingResponse`, storage and maintenance modules. Reuse `tests/integration/test_registration.py:sample_audio`, `test_media.py`, and `test_storage_qualification.py` for byte range, admission, and storage invariants. |
| Queries and commands | `support_views.py` for policies and projections, `catalog.py:_page` for cursor mechanics, `support_commands.py` and `reviews.py` for locked, versioned effects, and `persistence/schema_v1.py` for authoritative columns and constraints. Use `tests/integration/test_ticketing.py:ticket_stack` and its scope, race, correction, and reassignment cases. |
| Job and AI lifecycle | `jobs.py`, `runs.py`, `workflow.py`, `pipeline.py`, `real_pipeline.py`, and `providers.py:SCENARIOS`. Reuse `test_worker.py`, `test_pipeline.py`, `test_end_to_end.py`, provider contracts, and `test_part2_durable.py`. |
| Runtime and cutover | `compose.yaml`, `deploy/edge-nginx.conf.template`, `deploy/support-realm.json`, `Dockerfile`, `migrations/versions/0001_identity.py` through `0004_ticketing.py`, `Makefile`, `.github/workflows/verify.yml`, `scripts/isolated_gate.py`, and `scripts/coverage_gate.py`. Use the default mock bindings and the `pipeline` profile for ordinary UI work. |
