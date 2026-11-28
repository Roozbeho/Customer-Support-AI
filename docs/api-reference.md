# API reference

The development edge serves the OpenAPI document at `/openapi.json`. Implemented business endpoints use `/api/v1` and verify Keycloak bearer tokens. Resource identifiers are UUIDs and timestamps are ISO-8601 with offsets. Validation, authorization and conflict errors use the shared error envelope and include a request ID.

| Endpoint | Current behavior |
|---|---|
| `GET /health/live` | Process liveness |
| `GET /health/ready` | PostgreSQL connectivity and Alembic head check |
| `POST /api/v1/calls`, `GET /api/v1/calls/{id}/processing-status` | Authenticated durable recording registration and current job state |
| `GET /api/v1/calls`, `GET /api/v1/calls/{id}` | Source-, actor- and role-scoped call metadata |
| `GET /api/v1/calls/{id}/transcripts`, `GET /api/v1/calls/{id}/complaints` | Audited originals and scoped complaint list |
| `POST /api/v1/calls/{id}/reprocess` | New versioned run over the original recording. Returns HTTP 202 and parent lineage |
| `GET /api/v1/jobs`, `GET /api/v1/jobs/{id}`, `GET /api/v1/jobs/{id}/stages` | Scoped processing state |
| `POST /api/v1/jobs/{id}/retry`, `POST /api/v1/jobs/{id}/cancel` | Authorized state commands |
| `GET /api/v1/complaints`, `GET /api/v1/complaints/{id}`, `GET /api/v1/complaints/{id}/evidence`, `GET /api/v1/complaints/{id}/predictions` | Complaint metadata, original evidence spans and privileged prediction results |
| `GET /api/v1/tickets`, `GET/PATCH /api/v1/tickets/{id}`, `GET /api/v1/tickets/{id}/history` | Scoped ticket list, detail, priority and department edits, and lifecycle history |
| `POST /api/v1/tickets/{id}/assign`, `POST /api/v1/tickets/{id}/transition` | Versioned assignment and state commands |
| `GET /api/v1/reviews`, `GET /api/v1/reviews/{id}` | Open assigned reviews for reviewers and global review history for managers |
| `POST /api/v1/reviews/{id}/assign`, `/approve`, `/correct`, `/reject` | Versioned assignment or human resolution |
| `GET /api/v1/calls/{id}/audio` | Authorized original streaming with single byte-range support |
| `GET /api/v1/users/me` | Current local application roles, department memberships and source grants |
| `POST /api/v1/users`, `GET /api/v1/users`, `GET/PATCH /api/v1/users/{id}` | Application super-administrator lifecycle |
| `POST/GET /api/v1/customers`, `GET/PATCH /api/v1/customers/{id}` | Authorized creation, list, detail, updates and archival |
| `POST/GET /api/v1/departments`, `GET/PATCH /api/v1/departments/{id}` | Configurable catalog with immutable codes and current activation |
| `POST/GET /api/v1/routing-policies`, `GET /api/v1/routing-policies/{id}`, `POST /api/v1/routing-policies/{id}/activate` | Immutable policy snapshots and activation |

Catalog creates and policy activation require an `Idempotency-Key`. Customer and department edits require `expected_version`. Catalog lists return `items` and `next_cursor`. Page size is 25 by default and at most 100. Customer lists filter by `source_id` and `active`. Department lists filter by `active` and enforce the caller's current memberships for department roles. Reuse a cursor with the same filters. Customer create uses the manual source by default.

`make seed` inserts ten illustrative departments and the first policy snapshot once. Repeated seed runs preserve department edits and active policy changes. A policy stores its department definitions as they existed at creation. Activation checks current department activity and preserves prior snapshots.

Call registration takes one multipart `audio` part and an aware `recorded_at`. It accepts optional `customer_id`, source-local `external_call_id` and a synthetic `scenario`. Supply `Idempotency-Key`. Successful registration returns HTTP 202 with `call_id`, `job_id`, initial status and a `Location` pointing to processing status. The recording and initial outbox row are durable at that point. A repeat uses the original acceptance response when its current authorization and request fingerprint match.

Ticket, review, and reprocessing commands require `expected_version`, a reason, and an `Idempotency-Key` on POST. For reprocessing, use the latest job's version. Replays check current scope. Review approval requires validated source evidence. A correction supplies a title and evidence spans referenced by segment UUID with zero-based, end-exclusive code point offsets. Resolution can create a first issue (`new`), link a known same-call `issue_id` (`link`), record a manager-confirmed `distinct` issue, or close an evidence-backed complaint with `no_ticket`. Reject an invalid proposal when it has no corrected evidence.
