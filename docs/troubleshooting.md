# Troubleshooting development runs

- **Docker network allocation fails.** Check for stopped project networks that the current run created. Use `docker compose -p <verified-test-project> down` with that project's original Compose files. This preserves named volumes. The isolated harness leaves the names and run evidence under `artifacts/`.
- **Readiness returns 503.** Check PostgreSQL health, run `make migrate`, and verify that the runtime role can read Alembic's revision. Check the private API listener's dependency endpoint for the other dependencies.
- **Upload returns 503.** Check Redis admission, spool capacity and private storage reachability. Preserve the idempotency key when retrying equivalent data. A reservation without a logical recording remains eligible for reconciliation after the lease expires.
- **Registration is queued.** Inspect `GET /api/v1/jobs/{id}/stages` with a manager token. Check publisher and worker logs using the response's request ID as a correlation key. The outbox, stage attempt and processed-event records describe durable progress.
- **The startup image is unavailable.** Verify the pinned digest and platform before using the approved mirror. See [deployment](deployment.md) and the [object store qualification](object-storage.md).
- **A recording is missing or corrupt.** Reconcile with the proper storage credential. An authorization error or storage outage does not prove an original is missing. See the [storage recovery procedure](object-storage.md).
- **A ticket or evidence link returns 404.** Check current role grants, primary or supporting department membership, and review assignment. See [authorization](authorization.md).
