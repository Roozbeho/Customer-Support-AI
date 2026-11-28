# Architecture decision records

**Status** Revised plan approved November 27, 2026. The storage substitution has conditional user authorization and awaits live qualification. These records describe decisions and verification gates. See the [independent findings](architecture-review.md) and [revised milestones](implementation-plan.md#4-milestones-and-acceptance-gates).

| ADR | Decision | Alternatives considered and trade-offs |
|---|---|---|
| 001 | Modular monolith with independent workers | Shared business rules and fewer consistency boundaries than microservices. Scale audio, text and routing workers independently. |
| 002 | FastAPI and Pydantic v2/Settings | Compared with Django/DRF and non-Python stacks. Typed OpenAPI and Python model ecosystem. Bound synchronous storage and media work outside the async event loop. |
| 003 | PostgreSQL, SQLAlchemy 2.x, Psycopg 3 and Alembic | Compared with document and alternative relational stores. Use constraints and transactional locks for business state and history, with explicit migration and fork-safe connection management. |
| 004 | Private S3-compatible SeaweedFS storage via boto3 | Replace the archived vulnerable MinIO Community build, subject to live qualification. Retain the generic adapter, private access and cross-system reconciliation. |
| 005 | RabbitMQ quorum queues and Celery prefork | Keep the mandated stack and three work queues. Confirmed at-least-once dispatch with observable quarantine. Single-node Compose keeps one broker failure domain. |
| 006 | Redis for expendable cache and throttling | Short safe catalog TTL and invalidation, with atomic rate counters. Upload admission fails closed when Redis abuse controls are unavailable. Reads retain proxy throttling and database correctness. |
| 007 | Transactional outbox, PostgreSQL state and recovery | Avoid acceptance followed by a best-effort publish. State transitions, outcomes and outbox scheduling commit together. Expect duplicate transport attempts. |
| 008 | Keycloak authentication, PostgreSQL RBAC and resource authorization | Keep token validation and business permissions distinct. Check current scopes on reads, writes and replays. |
| 009 | Independent classification and extraction from the original transcript | Classification uses original evidence and pinned policy. Persist branch state and join before routing. Summary prose has no decision authority. |
| 010 | Mock AI providers in Part 1 | CPU-only typed fixtures. Defer native serving, weights and real quality/throughput measurement. |
| 011 | Docker Compose and two Nginx entry points | Loopback-facing edge and private S3-only proxy from the same image. Single-node development infrastructure. Future HA and TLS topology need later qualification. |
| 012 | Stage-gated verification on real infrastructure | Use isolated Compose suites, live Celery, all required cases and measured evidence. Unit mocks serve component development. |
| 013 | Immutable results and stable call-level issue identity | Retry preserves finished work. Reprocess creates a new version. Manual linkage costs reviewer time and avoids guessing cross-run equivalence. |
| 014 | Disable external side effects in mock mode | Persist synthetic notification intent only. Reject mock providers in production and restrict egress in development/test. |
| 015 | Structured logs and basic Prometheus | Correlation IDs and a bounded label set. Defer distributed tracing and dashboards. |

## ADR 004 — Private S3 storage on SeaweedFS

**Date** Nov 27, 2026

**Status** Substitution conditionally authorized. Revised plan approved. Live qualification pending.

**Affected scope** Specification §§3, 4.2, 4.5, 4.7, 7 and milestones M2, M6, M7, M12–M14.

The prior MinIO Community pin has published issues affecting object integrity, with upstream fixes in a different edition. Proprietary license-file dependencies are outside the user's selected direction. Use the Apache-2.0 SeaweedFS 4.55 image pinned in the [plan](implementation-plan.md#2-toolchain-and-deployment-baseline). Review advisories and verify provenance again against the image under qualification. The original requirements for private storage, durability, cleanup and live operation remain mandatory. See [the upstream evidence and alternatives](architecture-review.md#storage-decision-and-evidence).

Use the generic `ObjectStorage` interface and boto3 SigV4. Deploy one SeaweedFS server with a dedicated PostgreSQL filer database, persistent master/volume data and explicit volume fsync at the bucket path. Isolate all control listeners. Keep separate scoped identities for bootstrap, upload, read and maintenance. Enable filer and volume signing, private buckets and public-access blocking. Restrict the internal proxy to ordinary S3 operations. Use authenticated API streaming for playback, and test real SigV4 presigned GET as an adapter capability.

Reserve an immutable attempt before PUT, require checksum and bounded readback, and finalize registration, job and outbox in one PostgreSQL commit after storage verification. Fence cleanup, retain tombstones, verify exact digest on restoration and preserve metadata history. Replays from retained registration bindings are reauthorized. This increases bounded I/O and makes the isolated filer database a storage dependency. Part 1 makes a single-node deployment. Qualify future multi-node replication and disaster recovery separately.

M2 proves signed SDK operations, identity and network negatives, multipart/abort, presigns, checksum/conditional writes and abrupt restart persistence. M6/M7 inject crashes across both commit boundaries and require transactional scope and retry behavior. If a mandatory requirement remains unmet, test Garage then Ceph RGW against the same requirements and return with the results for a replacement decision.

## ADRs 005 and 007 — Delivery, outbox and execution recovery

**Date** Nov 27, 2026

**Status** Approved as part of the revised plan. Verification pending.

**Affected scope** M7, M8, M10, M13 and E06–E08, E12–E14.

Use three durable quorum work queues, strict versioned Celery v2 JSON envelopes and a private quarantine target. Broker ACK plus no mandatory return is evidence of routed acceptance. Use tokened publisher claims and close uncertain channels. The outbox has one stable event per stage and generation. An uncertain send or a confirmed-but-unclaimed dispatch reuses that row and ID, with bounded re-arm; an execution retry increments generation. Duplicate broker deliveries remain normal.

Use database leases and heartbeats. Claim current eligible work, run outside a transaction, then commit artifacts, effects, processed marker and downstream scheduling under the fence. Use separate lock statements so join predicates read committed branch updates. Recover stalled queues and expired leases independently of Celery acknowledgment and broker delivery limits. Persist and audit PostgreSQL-controlled retries with bounded attempts/epochs. Use raw quarantine for restricted diagnosis and fresh authorized transitions for recovery.

Prove NACK and return handling, confirm-before-mark and effect-before-ACK crashes, competing publishers, slow-queue re-arm, database outages, real hard timeouts, child loss and poison redaction. Compare persisted outcomes and row identities after recovery.

## ADR 008 — OIDC trust boundary and scoped resource access

**Date** Nov 27, 2026

**Status** Approved as part of the revised plan. Verification pending.

**Affected scope** M4, M6, M7, M11, M12 and E11.

Validate exact public issuer, API audience, allowed algorithm, permitted token type and clients, lifetime and subject against fixed-URL key discovery. Map issuer/subject to PostgreSQL roles and current resource scopes. Restrict scripts and admin paths to their intended environment. Audit privileged operations. Serialize last-administrator changes. Separate full recording and transcript permission from department tickets and approved evidence. Managers explicitly assign open reviews. The current assignment controls reviewer access. Authorize replay and scope lists, counts and nested responses at query time.

Verify real browser and service-client assertions, rotation, active-token local revocation, stale optimistic versions, cross-department access, proxy forwarding and reviewer assignment/revocation. Protected streaming checks current scope at each request and consumes API bandwidth.

## ADRs 009 and 013 — Independent model inputs, immutable provenance and issue identity

**Date** Nov 27, 2026

**Status** Approved as part of the revised plan. Verification pending.

**Affected scope** M3, M9–M11 and E02–E04, E10, E12–E13.

Pin providers and policy per run. Schedule independent classifier and extractor from the committed original transcript. Summarize after extraction. Persist separate validated branch artifacts and gate routing via PostgreSQL. Summary prose is presentation only. Preserve original predictions, correction history and source coordinates when reprocessing. Stage retry carries the same successful siblings and provider bindings.

Aggregate, align and validate deterministic mocks in one routing stage while retaining separate artifacts. Create one ticket per stable call issue. A reviewer links a reprocessed candidate to a same-call issue. A support manager can authorize an explicitly distinct issue under the call lock, expected version and audited reason. Ticket access and owner are derived from verified current assignments. Semantic equivalence between real model runs remains a future business decision.

Verify both completion orders and branch failures, repeated callbacks, unchanged routing under summary variation, different per-run extraction IDs, competing review decisions, reprocessing versus retry, and reassignment versus department deactivation.

### Stable mock issue identity

An automatic issue ID derives from the call ID and the sorted original segment ordinals and code-point offsets. Per-run extraction IDs remain the keys for candidate history. Reprocessed candidates enter review, where a same-call link keeps the existing ticket and primary assignment. A support manager can explicitly open a distinct issue. The route transaction locks department rows in ID order and compares their current activity and identity to the pinned policy before inserting assignments.

## Change record format

For each material future decision, record its ID and title, date, status, context, options, decision, consequences, mitigation, affected contracts and milestones, verification and approval state. Update the matching specification references or mark a superseding deviation explicitly. Record executed evidence in [implementation progress](implementation-progress.md).

### Celery delivery rejection and recovery

The prefork consumer uses a narrow override for unknown, malformed and undecodable deliveries. It records a fixed rejection class and rejects into the restricted broker quarantine. The default Celery diagnostic path can include body and headers. Worker or database failures rely on durable lease expiry or confirmed-event rearm. If a database driver raises during outcome commit, the worker checks the durable processed-event marker before deciding whether to acknowledge.

### Review follow-up on provider provenance

The independent review confirmed three validation gaps. A missing classification score is represented as absent and prevents automatic assignment at any threshold. The original transcript has one canonical text representation, constructed by joining the ordered segment strings with U+0020. Summary items require valid, nonempty evidence. Unsafe candidates are omitted from summaries while their extraction and review history remain available. Existing stored artifacts stay immutable.
