# Customer Support AI · Architecture and operating guide

Customer Support AI ingests Persian support-call recordings, stores the originals, processes them asynchronously, and turns evidence-backed complaints into departmental tickets or human reviews. One call can yield several issues, a single issue with supporting departments, or no complaint.

- **Part 1** runs entirely on CPU with deterministic Persian fixtures and synthetic routing.
- **Part 2** adds local Taraneh-WLarge transcription, local Mizan-v3-3B classification, and an authorized synthetic GapGPT verification path. The verification report records actual CUDA and real synthetic end-to-end results.
- **Part 3** covers the planned frontend, telephony and CRM integrations, external notifications and production engineering. The available browser interface is the FastAPI API documentation.

See the [Part 1 verification report](final-verification-report.md) and [Part 2 verification report](part2/final-verification-report.md) for measured results and remaining gates.

## Architecture

```mermaid
flowchart LR
    Client --> Edge[Nginx edge]
    Edge --> API[FastAPI]
    Edge --> IDP[Keycloak]
    API --> IDP
    API --> DB[(PostgreSQL)]
    API --> Redis[(Redis)]
    API --> S3[Private S3 proxy and SeaweedFS]
    DB --> Publisher[Outbox publisher]
    Publisher --> Broker[RabbitMQ]
    Broker --> Audio[Celery audio worker]
    Broker --> Text[Celery text worker]
    Broker --> Routing[Celery routing worker]
    Audio --> S3
    Audio --> DB
    Text --> DB
    Routing --> DB
    Maintenance[Maintenance] --> DB
    Maintenance --> S3
    Audio -. Part 2 .-> ML[Host ML runner over Unix socket]
    Text -. Part 2 .-> ML
    Routing -. Part 2 .-> ML
    Text -. Approved synthetic export .-> LLM[GapGPT through restricted proxy]
```

| Component | Responsibility |
|---|---|
| Nginx | Publishes a loopback edge, enforces request and upload limits, forwards API and selected OIDC routes, and keeps storage and administrative endpoints private. |
| FastAPI, Pydantic, HTTPX | Validates inputs, authorizes operations, registers uploads and exposes OpenAPI, read projections and state commands. |
| Keycloak | Issues RS256 OIDC access tokens. The API validates issuer, audience, allowed client, expiry and signature via JWKS. A local PostgreSQL identity linked by issuer and subject supplies current application grants. |
| PostgreSQL, SQLAlchemy, Psycopg, Alembic | Authoritative calls, identities, policy snapshots, jobs, stages, transcripts, evidence, predictions, ticket and review history, audit rows, idempotency and outbox. Alembic owns schema upgrades. Separate databases hold Keycloak data and SeaweedFS filer metadata. |
| SeaweedFS via boto3 | Stores private original recording bytes. PostgreSQL records the object reference, SHA-256 and media metadata. Runtime storage permissions distinguish upload, read and maintenance. |
| RabbitMQ, Celery | Deliver small JSON messages with work identifiers to separate audio, text and routing workers. Delivery is at least once. |
| Publisher and maintenance | Publish committed outbox events with confirms, reconcile stale work and uploads, and reschedule eligible attempts. |
| Redis | Supports ephemeral controls such as upload rate limits. Durable work state resides in PostgreSQL. |
| Host ML runner and GapGPT proxy | Part 2 isolates model processes from the API and limits live network access to the authorized text worker path. |
| Logging and metrics | Structured logs carry request and event correlation identifiers. Internal Prometheus metrics expose operational signals. |

The repository is a modular monolith sharing one application package across the API, publisher, maintenance and workers. Start code navigation at [api.py](../src/support_ai/api.py), [registration.py](../src/support_ai/registration.py), [workflow.py](../src/support_ai/workflow.py), [pipeline.py](../src/support_ai/pipeline.py), [real_pipeline.py](../src/support_ai/real_pipeline.py) and [compose.yaml](../compose.yaml). See the [database schema](database-schema.md), [architecture decisions](architecture-decisions.md), [broker topology](message-broker.md) and [storage qualification](object-storage.md) for the detailed contracts.

## Recording-to-ticket flow

1. An authorized caller submits a multipart recording and an idempotency key. The API probes the file, enforces media limits, hashes it, and writes the original to private storage. Database and object storage commit separately. Upload bookkeeping and reconciliation cover interrupted or ambiguous writes.
2. The final PostgreSQL transaction registers the call, creates a job with pinned provider and policy versions, and writes its initial outbox event. HTTP 202 means durable acceptance. Workers can pick up the event after a broker outage.
3. The publisher dispatches queued work. Workers claim stages under leases and use fencing tokens to guard writes from expired owners. Stage outputs and downstream outbox entries commit together. Duplicate deliveries are safe, and retryable failures use bounded backoff.
4. Audio verification and ASR persist an original transcript and segments with source audio timings. Derived normalization is stored separately. Both classification and complaint extraction read the immutable original transcript independently. In mock mode a fixture selects their input. With real providers the classifier reads original text and policy definitions, and GapGPT can supply extraction and summary from one validated response.
5. A durable join waits for both branches and any required summary. Routing uses original evidence, model decisions and the pinned policy. Multiple real complaints can receive separate Mizan passes over their evidence. Unsupported evidence, disagreements and low confidence lead to review. Summary prose is for presentation.
6. A complaint may have a primary department and supporting departments. The stable issue identifier enforces one ticket per issue. Human review can correct evidence and routing, create a new or distinct issue, link a prior issue, record a complaint without a ticket, or reject a proposal. Reprocessing creates new artifacts and proposals while retaining the original recording and history.
7. Ticket assignment and state changes append history. Synthetic notification intents remain in PostgreSQL.

A retry resumes a failed job using eligible stages and retained successful artifacts. Cancellation stops eligible queued or processing work and fences stale results. Reprocessing starts a new run after the latest run is terminal and uses its version for concurrency control. See [reliability](reliability.md) and the [processing pipeline](processing-pipeline.md).

## Run the system

- [Real run](#real-run--host-model-runner-with-docker-compose) starts Taraneh and Mizan on the host and connects the Docker workers through the local ML overlay.
- [Mock run](#mock-run--cpu-fixtures-with-docker-compose) starts the base Docker Compose stack and uses CPU-only fixtures.

### Real run — host model runner with Docker Compose

Use the same API, database and asynchronous workflow. The default Compose stack selects mock providers. The local ML overlay switches new jobs to the reviewed real binding. Existing jobs retain their pinned provider and policy identifiers.

This setup uses the repository and model cache paths on this machine, the public ECR library mirror, and the existing tagged Keycloak image. It assumes the pinned local model assets and CUDA environment are already available. See the [download policy](part2/02-runtime-and-download-policy.md) and [host runtime setup](part2/local-ml-runtime.md).

#### Terminal 1 — start the host model runner

```bash
cd /home/roozbeh/programming/DL/customer-support-ai

export SUPPORT_ML_WORKER_GID="$(id -g)"
support_project="/run/user/$(id -u)/support-ai/synthetic"
export SUPPORT_ML_SOCKET_DIR="$support_project/socket"

scripts/local_ml_runner.sh \
  --hub /home/roozbeh/.cache/huggingface/hub \
  --project-dir "$support_project" \
  --worker-gid "$SUPPORT_ML_WORKER_GID" \
  --gpu-index 0
```

Keep this terminal open. The runner verifies the cached model files before serving requests. The worker containers connect through the Unix socket under `$SUPPORT_ML_SOCKET_DIR`.

#### Terminal 2 — start Docker Compose with the local ML overlay

```bash
cd /home/roozbeh/programming/DL/customer-support-ai

export SUPPORT_LIBRARY_REGISTRY=public.ecr.aws/docker/library
export SUPPORT_KEYCLOAK_IMAGE=support-m02-keycloak:26.8.2-75b5c435a83b
export SUPPORT_ML_WORKER_GID="$(id -g)"
export SUPPORT_ML_SOCKET_DIR="/run/user/$(id -u)/support-ai/synthetic/socket"

support_compose="docker-compose -f compose.yaml -f compose.local-ml.yaml"

make build COMPOSE="$support_compose"
make up STACK=infra COMPOSE="$support_compose"
make migrate COMPOSE="$support_compose"

docker-compose -f compose.yaml -f compose.local-ml.yaml \
  run --rm --no-deps \
  -e SUPPORT_AI_MOCK_PROVIDERS=true \
  api python -m support_ai.seed

make up STACK=pipeline COMPOSE="$support_compose"

export BASE="http://127.0.0.1:${SUPPORT_EDGE_PORT:-18080}"
curl -fsS "$BASE/health/ready"
test -S "$SUPPORT_ML_SOCKET_DIR/runner.sock"
```

The seed command requires synthetic mode. Its override applies only to the one-off seed container, while the overlay selects real providers for new jobs. The HTTP readiness check covers the database and migrations. The socket check confirms the socket exists. Runner output and the job's stage results show whether inference ran successfully.

#### Submit a real-provider development job

Follow the [administrator token steps](#obtain-a-development-administrator-token) in Terminal 2. Use a synthetic Persian speech file for ASR and omit the mock `scenario` field.

```bash
AUDIO=/path/to/synthetic-persian-speech.wav
UPLOAD_KEY=$(key)
ACCEPTED=$(api "$API/calls" -H "Idempotency-Key: $UPLOAD_KEY" \
  -F "recorded_at=$(date -u +%FT%TZ)" \
  -F "audio=@$AUDIO;type=audio/wav")
CALL=$(jq -er '.call_id' <<<"$ACCEPTED")
JOB=$(jq -er '.job_id' <<<"$ACCEPTED")
api "$API/calls/$CALL/processing-status" | jq
api "$API/jobs/$JOB/stages" | jq
api "$API/calls/$CALL/transcripts" | jq
api "$API/reviews?job_id=$JOB" | jq
```

Repeat the read commands as processing advances. This overlay runs local Taraneh and Mizan inference. GapGPT requires the separate [authorized synthetic verification launcher](part2/local-ml-runtime.md#paid-synthetic-verification), with its pinned recording, restricted proxy, secure key file and persistent attempt ledger. With export withheld, inspect the review outcome. The documented paid verification budget has already been used.

To shut down, run `docker-compose -f compose.yaml -f compose.local-ml.yaml --profile pipeline down` in Terminal 2, then stop the runner with Ctrl+C in Terminal 1. Compose keeps the named volumes.

Taraneh decodes, resamples, segments and transcribes Persian audio with source-aligned timing, using CUDA first and the approved fallback ladder if needed. Mizan uses CUDA bitsandbytes NF4 double-quantized INT4 and its native SystemOne head. The runner verifies local assets offline, serializes GPU residency across model children and checks release of the prior CUDA process before switching. Speaker roles and diarization are outside this implementation. The authorized GapGPT adapter uses `qwen3.6-35b-a3b`, validates quotes against the original transcript and persists one shared extraction/summary result. Real outcomes may require human review. See the [Taraneh](part2/03-taraneh-asr.md), [Mizan](part2/04-mizan-int4.md) and [GapGPT](part2/05-gapgpt-llm.md) contracts.

### Mock run — CPU fixtures with Docker Compose

Use this mode to exercise the complete support workflow with deterministic Persian fixtures and CPU-only Docker services.

Run these commands from the repository root on a Docker-enabled Linux host. You need a running Docker daemon and either the Compose plugin or the standalone Compose binary. The examples use Bash, curl, jq and OpenSSL on the host. The application and FFmpeg run inside Docker.

#### Build, initialize and start

```bash
docker info >/dev/null
if docker compose version >/dev/null 2>&1; then
  DC=(docker compose)
else
  DC=(docker-compose)
fi
"${DC[@]}" version

# Build the API image shared by the application, workers and migration service.
"${DC[@]}" build api
# Start the API, edge and infrastructure, including storage bootstrap.
"${DC[@]}" up -d --wait postgres redis rabbitmq keycloak seaweedfs s3 api edge
# Apply the schema and seed the local administrator, departments and policy.
"${DC[@]}" run --rm migrate
"${DC[@]}" run --rm --no-deps api python -m support_ai.seed
# Start asynchronous processing and inspect the stack.
"${DC[@]}" --profile pipeline up -d --wait
"${DC[@]}" --profile pipeline ps

export BASE="http://127.0.0.1:${SUPPORT_EDGE_PORT:-18080}"
curl -fsS "$BASE/health/live"
curl -fsS "$BASE/health/ready"
```

Both health requests should return HTTP 200. Open `$BASE/docs` in your browser for Swagger UI. The edge is bound to loopback and publishes the API and selected Keycloak routes. Use the same loopback host and port for the browser and API calls, since the token issuer and redirect URI depend on that address. If you set a custom port or realm in a Compose env file, set the matching `BASE` and `REALM` in the walkthrough shell.

For the equivalent Make workflow, use `make build`, `make up STACK=infra`, `make migrate`, `make seed`, and `make up STACK=pipeline` in that order. Pass `COMPOSE=docker-compose` to those targets when using the standalone binary. The host-side development commands also use Python 3.12.16 and uv 0.13.10. See [development deployment](deployment.md) and [.env.example](../.env.example).

#### Submit a call and read its results

First follow the [administrator token steps](#obtain-a-development-administrator-token) in the same shell.

```bash
"${DC[@]}" exec -T api sh -ec '
  fixture=$(mktemp /tmp/support-demo.XXXXXX)
  trap "rm -f $fixture" EXIT
  ffmpeg -y -hide_banner -loglevel error \
    -f lavfi -i "sine=frequency=440:sample_rate=16000" \
    -t 2 -c:a pcm_s16le -f wav "$fixture"
  cat "$fixture"
' > fixture.wav
UPLOAD_KEY=$(key)
ACCEPTED=$(api "$API/calls" -H "Idempotency-Key: $UPLOAD_KEY" \
  -F 'recorded_at=2026-11-27T12:00:00Z' \
  -F 'scenario=single_logistics' -F 'audio=@fixture.wav;type=audio/wav')
CALL=$(jq -er '.call_id' <<<"$ACCEPTED")
JOB=$(jq -er '.job_id' <<<"$ACCEPTED")
for attempt in {1..30}; do
  STATUS=$(api "$API/calls/$CALL/processing-status" | jq -er '.status') || break
  printf '%s\n' "$STATUS"
  case "$STATUS" in queued|processing) sleep 2 ;; *) break ;; esac
done
api "$API/jobs/$JOB/stages" | jq
api "$API/calls/$CALL/transcripts" | jq
api "$API/calls/$CALL/complaints" | jq
api "$API/tickets?call_id=$CALL" | jq
```

The tone supplies valid audio. In mock mode `single_logistics` produces a fixture transcript, an evidence-backed logistics complaint and a synthetic ticket. Try `multiple_complaints`, `no_complaint`, `low_confidence` or `invalid_evidence` with a fresh idempotency key per upload, then compare tickets, reviews and stages. See [all mock scenarios](mock-ai-providers.md).

#### Use the results and stop the stack

After the logistics example reaches `completed`, inspect the ticket and its source evidence. The ticket ID and complaint ID come from separate API resources.

```bash
TICKET=$(api "$API/tickets?call_id=$CALL" | jq -er '.items[0].id')
COMPLAINT=$(api "$API/calls/$CALL/complaints" | jq -er '.items[0].id')
api "$API/tickets/$TICKET" | jq
api "$API/tickets/$TICKET/history" | jq
api "$API/complaints/$COMPLAINT/evidence" | jq
```

For a human-review example, repeat the upload block with `scenario=low_confidence`. After the new job reaches `needs_review`, list its reviews with `api "$API/reviews?job_id=$JOB" | jq`. Open the returned review ID with `GET /reviews/REVIEW`, inspect the original evidence and choose an eligible action from the review API below.

```bash
"${DC[@]}" --profile pipeline logs --tail=100 api publisher worker-audio worker-text worker-routing
"${DC[@]}" --profile pipeline down
```

The shutdown preserves named volumes. Start again with the same Compose project and settings to reuse stored data. For an API-only Python process during development, use `uv run --locked python -m support_ai` at port 8000. Use the full Docker stack for the workflow above.

### Obtain a development administrator token

Run these steps after starting either stack. The seeded human administrator is `synthetic-admin` in the default `support-dev` realm. Use the configured `SUPPORT_BROWSER_PASSWORD`, which defaults to `synthetic-browser-only` on the local synthetic stack. An OIDC client can use public client `support-browser`, authorization code with S256 PKCE, and redirect URI `$BASE/docs/oauth2-redirect`. To perform that flow in Bash:

```bash
REALM="${SUPPORT_REALM:-support-dev}"
OIDC="$BASE/realms/$REALM/protocol/openid-connect"
REDIRECT="$BASE/docs/oauth2-redirect"
VERIFIER=$(openssl rand -hex 32)
CHALLENGE=$(printf '%s' "$VERIFIER" | openssl dgst -sha256 -binary |
  openssl base64 -A | tr '+/' '-_' | tr -d '=')
STATE=$(openssl rand -hex 16)
printf '%s/auth?client_id=support-browser&redirect_uri=%s&response_type=code&scope=openid&state=%s&code_challenge=%s&code_challenge_method=S256\n' \
  "$OIDC" "$REDIRECT" "$STATE" "$CHALLENGE"
```

Open the printed URL in a browser, sign in, compare the returned `state` with `$STATE` and copy the one-time `code` from the redirect URL. Exchange it immediately in the same shell.

```bash
read -r -s -p 'Authorization code: ' CODE
printf '\n'
ACCESS_TOKEN=$(curl -fsS "$OIDC/token" \
  --data-urlencode grant_type=authorization_code \
  --data-urlencode client_id=support-browser \
  --data-urlencode "redirect_uri=$REDIRECT" \
  --data-urlencode "code=$CODE" --data-urlencode "code_verifier=$VERIFIER" |
  jq -er '.access_token')
unset CODE VERIFIER
API="$BASE/api/v1"
api() { curl -fsS -H "Authorization: Bearer $ACCESS_TOKEN" "$@"; }
key() { openssl rand -hex 16; }
api "$API/users/me" | jq
```

Dev access tokens last five minutes. Renew the token when needed. An integration client uses `support-ingest` with client credentials against the same token endpoint, its configured secret, and a local enrollment with `integration_service` plus source grants. A service upload selects its source from its grant, so a service used for registration needs exactly one source. Managers upload under the manual source. See [authentication](authentication.md) and [authorization](authorization.md).

## API operating reference

Use the `api` and `key` shell functions from the walkthrough. Business paths below are relative to `$API`, which includes `/api/v1`. Replace uppercase identifiers with UUIDs returned by earlier requests. All business calls require a bearer token. Send JSON with `Content-Type: application/json`, or use curl's `--json`. Uploads use multipart. Use ISO 8601 timestamps with explicit offsets.

List endpoints marked **paged** return `items` and `next_cursor`. Default `limit` is 25, maximum 100. Send `cursor` with the same filters to fetch the next page. Use `--get --data-urlencode "cursor=$CURSOR"` to encode the value. A null cursor ends the list.

For every POST below send an `Idempotency-Key`. Keep the key and request unchanged when retrying the same operation after an ambiguous response. Use a new key for a new operation. For versioned commands fetch the current record first and send its `version` as `expected_version`. A concurrent edit can return 409. Read current state before submitting another command. POST creates for catalog and identity return 201. Call registration, job retry and call reprocessing return 202. Standard reads and other successful commands return 200, with 206 for a valid recording range.

### Service and contract endpoints

These paths are relative to `$BASE`.

| Method and path | How to use it |
|---|---|
| `GET /health/live` | Run `curl -fsS "$BASE/health/live"` to check that the API process responds. |
| `GET /health/ready` | Run `curl -fsS "$BASE/health/ready"` to check application database connectivity and Alembic head. A 503 can indicate a missing migration. |
| `GET /health/dependencies` | Query the API internally at port 8000 from an allowed network. Reports dependency availability, including storage, Redis, broker and the OIDC endpoint. |
| `GET /metrics` | Scrape the API internally at port 8000 for Prometheus-format HTTP and workflow metrics. The development edge does not publish this route or dependency diagnostics. |
| `GET /openapi.json` | Download the schema for request fields, types and client generation. |
| `GET /docs`, `GET /redoc` | Open interactive Swagger UI or ReDoc. `GET /docs/oauth2-redirect` serves the OAuth redirect page used by the browser flow. |

### Calls and jobs

| Method and path | Inputs, results and permissions |
|---|---|
| `POST /calls` | Send one `audio` part plus `recorded_at`. Optional fields are `customer_id`, `external_call_id` and mock `scenario`. Managers use the manual source. Integration services use their single granted source. Source-local external IDs identify calls within a source. Accepts WAV, MP3, OGG, FLAC and M4A with matching media type, extension and actual format. Defaults cap recordings at 32 MiB and 900 seconds. Read `call_id`, `job_id` and the `Location` header. |
| `GET /calls` | **Paged.** Filter by `source_id`, `customer_id` (manager only), latest job `state`, `since` and `until`. Managers see full metadata, auditors receive a sanitized projection, and integration services see granted sources. |
| `GET /calls/CALL` | Call metadata for one registered call under the same visibility rules. |
| `GET /calls/CALL/processing-status` | Poll the latest job. Returns call and job UUIDs and a lowercase status. The accepted job ID can be queried directly if another run starts later. |
| `GET /calls/CALL/audio` | Managers stream the audited original. Run `api "$API/calls/$CALL/audio" -o recording.wav` for a known WAV. Send a single `Range: bytes=0-1023` header for partial content. Use the returned content type for other formats. |
| `GET /calls/CALL/transcripts` | Managers retrieve audited original transcripts across runs, with segment UUIDs, text and audio timing. Use the run-specific segment IDs for evidence. |
| `GET /calls/CALL/complaints` | **Paged.** Returns visible complaints for that call. |
| `POST /calls/CALL/reprocess` | Manager submits `expected_version` from the latest job and a `reason` once reprocessing is eligible. Returns a queued job, `parent_job_id` and new job URL in `Location`. |
| `GET /jobs` | **Paged.** Filter by `state` or `call_id`. Managers see all jobs, integration services see their sources. |
| `GET /jobs/JOB` | Inspect a specific job, its state, version and run lineage under job visibility rules. |
| `GET /jobs/JOB/stages` | Managers inspect the stage list, attempts and safe error information. |
| `POST /jobs/JOB/retry` | Managers send `expected_version` and `reason` for an eligible failed job. Bounded by stage retry policy. |
| `POST /jobs/JOB/cancel` | Managers send `expected_version` and `reason` for an eligible active job. Read its returned state. |

Example command for retry, cancel or reprocess. Set `COMMAND_PATH` to the appropriate path from the table and `VERSION` to the freshly read job version.

```bash
api "$API$COMMAND_PATH" -H "Idempotency-Key: $(key)" \
  --json "$(jq -nc --argjson version "$VERSION" \
    '{expected_version:$version,reason:"Synthetic operator check"}')" | jq
```

Job states are `QUEUED`, `PROCESSING`, `NEEDS_REVIEW`, `COMPLETED`, `FAILED` and `CANCELLED`. Inspect reviews when a job needs review. A completed job may produce zero tickets.

### Complaints, tickets and reviews

Managers can view the support workflow across departments. Department users receive approved complaints, evidence excerpts and tickets within active primary or supporting assignments. An assignment to one issue does not expose the entire recording or transcript. AI reviewers can see open reviews assigned to them.

| Method and path | Inputs, results and permissions |
|---|---|
| `GET /complaints` | **Paged.** Filter by `call_id`, `department_id` or `resolution`. Use returned IDs for detail. |
| `GET /complaints/COMPLAINT` | Fetch one visible complaint with call/job linkage and current projection. |
| `GET /complaints/COMPLAINT/evidence` | Read original evidence excerpts and references for a visible complaint. |
| `GET /complaints/COMPLAINT/predictions` | Retrieve prediction artifacts for the complaint's job. Managers have access. ML engineers are restricted to synthetic artifacts. |
| `GET /tickets` | **Paged.** Filter by `call_id` or `state`. Returns ticket UUIDs, status, assignments and versions. |
| `GET /tickets/TICKET` | Inspect one visible ticket before acting. |
| `GET /tickets/TICKET/history` | Read state and action history. Manager views include additional actor, reason and assignment details. |
| `PATCH /tickets/TICKET` | Managers send `expected_version`, `reason`, and the changed fields among `priority` (1–5), `primary` and `supporting` (department codes). Routing changes can clear an ineligible assignee. |
| `POST /tickets/TICKET/assign` | Send `expected_version`, `reason` and `assignee_id` (eligible application user UUID or null to unassign when allowed). Available to managers and the primary department manager. |
| `POST /tickets/TICKET/transition` | Send `expected_version`, `reason` and `state`. Managers, primary department managers and the assigned primary department employee can perform eligible transitions. Rejection is privileged. |
| `GET /reviews` | **Paged.** Filter by `job_id` or `state`. Managers see review history and reviewers see their assigned open work. |
| `GET /reviews/REVIEW` | Read a visible review's proposal, routing and scoped evidence. Read its version before mutation. |
| `POST /reviews/REVIEW/assign` | Manager sends `expected_version`, `reason`, and `reviewer_id` (eligible application user UUID or null). |
| `POST /reviews/REVIEW/approve` | Manager or assigned reviewer sends `expected_version`, `reason`, optional `disposition` and `issue_id` for a link. Approval requires validated original evidence. |
| `POST /reviews/REVIEW/correct` | Send the approval fields plus `title`, nonempty `evidence`, optional `requested_action`, `resolved`, and optional `priority`. When opening a ticket include `primary` and optional distinct `supporting` department codes. |
| `POST /reviews/REVIEW/reject` | Send `expected_version` and `reason` to reject a proposal, for example when the source lacks usable evidence. |

Typical ticket flow is `OPEN → ASSIGNED → IN_PROGRESS → RESOLVED → CLOSED`. In-progress tickets can move to `WAITING_FOR_CUSTOMER`. Waiting tickets can resume or resolve, and resolved tickets can reopen to `IN_PROGRESS`. Eligible assigned tickets can be unassigned, and managers can reject eligible open or assigned tickets. See the [ticket state diagram](processing-pipeline.md).

```json
{"expected_version":1,"reason":"Synthetic routing check","priority":3,"primary":"logistics","supporting":["sales"]}
```

That body patches a ticket. For assignment replace the routing fields with `"assignee_id":"USER_UUID"`. For a transition replace them with `"state":"IN_PROGRESS"` and use the version returned after assignment.

Review dispositions are `new` (default), `link` (same-call existing issue UUID required), `distinct` (manager-confirmed separate issue) and `no_ticket`. Review resolution appends a revision. Evidence in a correction points to the original run's segment with zero-based, end-exclusive Unicode code point offsets. Use a real segment UUID from the response and choose offsets that support the title.

```json
{
  "expected_version": 1,
  "reason": "Confirmed against the original segment",
  "disposition": "new",
  "title": "تاخیر در تحویل",
  "evidence": [{"segment_id": "SEGMENT_UUID", "start": 0, "end": 12}],
  "primary": "logistics",
  "supporting": [],
  "priority": 2
}
```

### Customers, departments and routing policies

Managers maintain the catalog. Department users can read departments within their memberships. The seed creates ten examples and an initial active policy once.

| Method and path | Inputs and results |
|---|---|
| `POST /customers` | JSON `display_name` plus optional `source_id` (defaults to manual), `external_id` and string-to-string `metadata`. Returns the customer UUID for upload. |
| `GET /customers` | **Paged.** Filter by `source_id` or `active=true/false`. |
| `GET /customers/CUSTOMER` | View one customer and its version. |
| `PATCH /customers/CUSTOMER` | Send `expected_version` and any changed `display_name`, `metadata` or `archived`. Set `archived: true` to archive. |
| `POST /departments` | Send `code`, `name`, `description`, `responsibilities`, `routing_instructions` and optional `active`. Codes are stable lowercase identifiers. Labels such as `no_complaint` and `insufficient_information` are reserved. |
| `GET /departments` | **Paged.** Filter by `active`. IDs are used for memberships. Codes are used for routing. |
| `GET /departments/DEPARTMENT` | View a department's current definitions and version. |
| `PATCH /departments/DEPARTMENT` | Send `expected_version` and changes to `name`, `description`, `responsibilities`, `routing_instructions` or `active`. The code stays stable. |
| `POST /routing-policies` | Send `name`, `threshold` from 0 to 1 and a nonempty list of active `department_codes`. Stores a new immutable snapshot. |
| `GET /routing-policies` | **Paged.** List policy revisions and identify the active snapshot. |
| `GET /routing-policies/POLICY` | Retrieve a specific snapshot, including its stored department definitions. |
| `POST /routing-policies/POLICY/activate` | Send the idempotency header with an empty body. Activation checks current department activity and affects future runs. |

```bash
api "$API/customers" -H "Idempotency-Key: $(key)" \
  --json '{"display_name":"مشتری آزمایشی","metadata":{"demo":"true"}}' | jq
api "$API/departments?active=true" | jq
POLICY=$(api "$API/routing-policies" -H "Idempotency-Key: $(key)" \
  --json '{"name":"Demo logistics","threshold":0.75,"department_codes":["logistics"]}' |
  jq -er '.id')
# Optional in an isolated demo. This changes routing for later runs.
api -X POST "$API/routing-policies/$POLICY/activate" -H "Idempotency-Key: $(key)" | jq
```

### Identities and audit

| Method and path | Inputs, results and permissions |
|---|---|
| `GET /users/me` | Any enrolled active identity can inspect its application UUID, roles, department UUIDs and source UUIDs. |
| `GET /users` | Super administrator lists up to 25 users. Pass the last UUID as `after` for the next batch. Returns an array. |
| `GET /users/USER` | Super administrator inspects one application user, grants and version. |
| `POST /users` | Super administrator sends their own bearer token and a JSON body with the target's verified Keycloak `access_token`, `roles`, optional `departments`, `sources`, `active` and `display_name`. The response omits tokens. |
| `PATCH /users/USER` | Super administrator sends `expected_version` and the desired permission sets. Include the full `roles`, `departments` and `sources` to retain grants. Set `active: false` to revoke access. The application preserves at least one active administrator. |
| `GET /audit-logs` | **Paged.** Managers and auditors query audit records, with optional `action`, `resource_type` and `resource_id` filters. For example, `api "$API/audit-logs?resource_type=call&resource_id=$CALL"`. |

Supported roles are `super_admin`, `support_manager`, `department_manager`, `department_employee`, `ai_reviewer`, `auditor`, `ml_engineer` and `integration_service`. Service identities must have only the integration role. For example, enroll a human reviewer with `{"access_token":"TARGET_ACCESS_TOKEN","roles":["ai_reviewer"],"display_name":"Demo reviewer"}`. Treat the target token as a secret. Role and scope changes take effect on later requests.

## Diagnose and verify

| Symptom | Where to look |
|---|---|
| 401 | Check access-token expiry, issuer URL, audience and client. Reissue the token. |
| 403 or unexpected 404 | Check `/users/me`, current grants, source, assignment and department activity. Some unauthorized resource reads use 404. |
| 409 | Inspect idempotency-key reuse, current object version, and whether the state change is eligible. |
| 413, 415 or 422 during upload | Check size, duration, real media content, extension, MIME type and multipart fields. |
| 429 | Honor `Retry-After` where supplied. Reuse the upload key for the same upload. |
| Calls stay queued | Check publisher, broker, all worker groups and maintenance logs. Query job and stage state before retrying. |
| 503 readiness | Check PostgreSQL and run the applicable migration against the correct project. A dependency error on another operation may require checking storage or OIDC. |
| Job needs review or produces no tickets | Check the job, reviews and complaints. Real results can require review and a clean no-complaint result can finish without a ticket. |
| Real runtime fails | Check the socket directory, worker group, pinned assets, host CUDA process ownership and recorded provider binding. |

API errors include an `error` object with `code`, `message`, `request_id` and `details`. Use the request ID to correlate logs. See [troubleshooting](troubleshooting.md).

```bash
make lint format-check typecheck
make test-unit test-contract
make clean-gate
make verify
```

The clean gate uses an isolated synthetic Compose stack. The full verification target runs quality checks, the applicable live infrastructure regression and coverage gates. Part 2 CUDA and paid synthetic verification have separate entry points. See the [testing guide](testing.md), [Part 2 handoff](part2/08-progress-and-handoff.md) and [Part 2 verification report](part2/final-verification-report.md) for evidence and prerequisites.
