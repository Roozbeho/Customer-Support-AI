<div align="center">

# Customer Support AI

**One call. Two complaints. The right ticket for each.**

When a customer calls about a late delivery and a missing refund, Customer Support AI turns that Persian recording into two separate tickets: one for logistics and one for finance. Each team can jump straight to the moment the customer described its issue. If the evidence is unclear, the system sends the issue to a human reviewer before routing it.

[Quick start](#quick-start) · [Workflow](#how-it-works) · [Architecture](#architecture) · [API](#api) · [Verification](#verification)

</div>

## What teams can do

| Workspace                   | What you can do                                                                                                                                                |
| --------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Call intake**             | Upload WAV, MP3, OGG, FLAC, or M4A. Follow progress, retry a failed job, or start a new run while keeping the original recording and earlier results.          |
| **Transcript and evidence** | Read the timestamped Persian transcript and available summary. Jump from a cited excerpt to the matching point in the recording when you have playback access. |
| **Human review**            | Assign uncertain proposals to a reviewer who can confirm, correct, reject, or link them to an existing issue, with a record of revisions.                      |
| **Department queues**       | Route each issue to a primary department and involve supporting departments. Assign an owner, update priority or status, and inspect ticket history.           |
| **Operations**              | Filter calls and tickets, view date- and department-scoped analytics, and manage department, customer, and routing policy records with authorized access.      |

## Quick start

Run the full application with deterministic Persian demo data on CPU. The demo uses local services and requires no GPU or AI provider key.

**Prerequisites** · Linux, Bash, Docker Engine with Docker Compose, Node.js `26.7.0`, and npm `11.19.0`. Run the following from the repository root. First-time setup may fetch locked dependencies and pinned images.

### Start the stack

```bash
npm --prefix frontend ci --no-audit --no-fund
npm --prefix frontend run build

compose=(docker compose)
if ! "${compose[@]}" version >/dev/null 2>&1; then
  compose=(docker-compose)
fi
demo_compose=("${compose[@]}" -f compose.yaml -f compose.frontend.yaml)

"${demo_compose[@]}" build api
"${demo_compose[@]}" up -d --wait postgres redis rabbitmq keycloak seaweedfs s3 api edge
"${demo_compose[@]}" run --rm migrate
"${demo_compose[@]}" run --rm --no-deps api python -m support_ai.seed
"${demo_compose[@]}" --profile pipeline up -d --wait
"${demo_compose[@]}" --profile pipeline ps
curl -fsS "http://127.0.0.1:${SUPPORT_EDGE_PORT:-18080}/health/ready"
```

### Try a call

1. Open [the local workspace](http://127.0.0.1:18080/) and sign in as `synthetic-admin` with `synthetic-browser-only` in the default `support-dev` realm. These credentials are for the isolated demo.
2. Go to **تماس‌ها** (Calls) → **بارگذاری تماس** (Upload call). Select a synthetic recording and enter its recording time.
3. Open the call detail to follow processing. The default fixture produces a logistics complaint and ticket. The [API examples](#api) cover calls with multiple complaints, uncertain evidence, and no complaint.

If you have FFmpeg installed, this command creates a short WAV for the demo. Demo transcripts come from fixtures, so the file can contain a tone.

```bash
ffmpeg -f lavfi -i 'sine=frequency=440:sample_rate=16000:duration=2' fixture.wav
```

<details>
<summary>Configuration, logs, and shutdown</summary>

| Task                                               | Where to look                                                                                                                                          |
| -------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Change the workspace port, realm, or demo password | Set `SUPPORT_EDGE_PORT`, `SUPPORT_REALM`, or `SUPPORT_BROWSER_PASSWORD` before starting Compose. See [application settings](.env.example).             |
| Use an existing Keycloak realm                     | Configure the `support-browser` callback, web origin, and logout URLs to match the workspace URL. See the [realm template](deploy/support-realm.json). |
| Check services if startup fails                    | Run `"${demo_compose[@]}" --profile pipeline ps` and `"${demo_compose[@]}" --profile pipeline logs --tail=100` in the same shell.                      |
| Stop the demo and retain named data volumes        | Run `"${demo_compose[@]}" --profile pipeline down` in the same shell.                                                                                  |

</details>

## How it works

A single call about a late delivery and a missing refund can produce two issues. Logistics receives the delivery ticket and finance receives the refund ticket, each with its own excerpt. If the refund evidence is unclear, the refund proposal goes to review. A call without a complaint can still have a summary.

```mermaid
flowchart TD
    Audio["Persian call recording"] --> ASR["ASR: Taraneh-WLarge · timestamped Persian transcription"]
    ASR --> Transcript["Original transcript"]
    Transcript --> Classify["Decision model: Mizan-v3-3B (SystemOne) · call classification"]
    Transcript --> Extract["LLM: qwen3.6-35b-a3b via GapGPT · complaint and evidence extraction"]
    Extract --> Validate["Validate excerpts against the transcript"]
    Validate --> Summary["Call highlights"]
    Classify --> Routing["Align complaints and apply routing policy"]
    Validate --> Routing
    Routing -->|Supported issue| Ticket["Department ticket"]
    Routing -->|Uncertain proposal| Review["Human review"]
    Routing -->|No complaint| Complete["Complete without a ticket"]
    Review -->|Approved issue| Ticket
```

In real AI mode, Taraneh-WLarge runs locally and produces segment IDs with audio timestamps. Mizan runs locally on CUDA with its native SystemOne head and INT4 NF4 double quantization. It can classify an individual complaint again from its original evidence when the call-level result is insufficient. GapGPT serves `qwen3.6-35b-a3b`. One saved, validated response supplies both complaint extraction and the summary. Routing uses classification, verified excerpts, and the policy pinned to the run.

## Architecture

```mermaid
flowchart TD
    Browser["Persian workspace in the browser"] --> Edge["Nginx edge"]
    Edge --> API["FastAPI"]
    Edge --> Identity["Keycloak sign-in"]
    API -->|Register calls and jobs| Database[("PostgreSQL")]
    API -->|Store and stream audio| Storage[("Private S3 storage")]
    API -->|Temporary controls| Cache[("Redis")]
    Database -->|Committed outbox events| Publisher["Outbox publisher"]
    Publisher --> Broker["RabbitMQ"]
    Broker --> Workers["Celery audio, text, and routing workers"]
    Workers -->|Persist processing results| Database
    Workers -->|Audio worker reads originals| Storage
```

| Layer                  | Stack and responsibility                                                                                                                                                                                            |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Workspace and edge** | React, TypeScript, Vite, and Ant Design power the Persian RTL workspace. Nginx serves the frontend and proxies API and OIDC traffic.                                                                                |
| **API and access**     | FastAPI and Pydantic expose REST endpoints and OpenAPI. Keycloak handles sign-in. The API checks roles and resource grants against PostgreSQL.                                                                      |
| **Data and media**     | PostgreSQL, SQLAlchemy, and Alembic manage jobs, transcripts, evidence, and versioned histories. Private SeaweedFS stores original audio through an S3-compatible gateway.                                          |
| **Background work**    | A transactional outbox dispatches jobs through RabbitMQ and Celery. Stage leases, fencing, and stable issue IDs protect against duplicate effects. Redis supports short-lived upload admission and playback grants. |
| **Observability**      | Structured logs include correlation IDs, and the internal API exposes Prometheus metrics.                                                                                                                           |

Uploads receive `202 Accepted` after the recording and initial job are registered durably. A new processing run keeps previous results and uses the original recording. Human corrections retain their revision history.

## API

Open [Swagger UI](http://127.0.0.1:18080/docs) or fetch the [OpenAPI contract](http://127.0.0.1:18080/openapi.json) with the demo running. Business endpoints use `/api/v1`. Integration clients can register recordings and check progress within their authorized source scope.

| Demo scenario         | Expected result                                                 |
| --------------------- | --------------------------------------------------------------- |
| `multiple_complaints` | Separate logistics and finance tickets with their own evidence. |
| `low_confidence`      | A proposal routed to human review.                              |
| `no_complaint`        | Processing completes without a ticket.                          |

<details>
<summary>Authenticate, upload, and query tickets with curl</summary>

Use the seeded Keycloak account and the public `support-browser` client with authorization code and S256 PKCE. The example uses Bash, curl, jq, and OpenSSL.

```bash
base_url="http://127.0.0.1:${SUPPORT_EDGE_PORT:-18080}"
oidc="$base_url/realms/${SUPPORT_REALM:-support-dev}/protocol/openid-connect"
redirect_uri="$base_url/docs/oauth2-redirect"
verifier="$(openssl rand -hex 32)"
challenge="$(printf '%s' "$verifier" | openssl dgst -sha256 -binary \
  | openssl base64 -A | tr '+/' '-_' | tr -d '=')"
state="$(openssl rand -hex 16)"
printf '%s/auth?client_id=support-browser&redirect_uri=%s&response_type=code&scope=openid&state=%s&code_challenge=%s&code_challenge_method=S256\n' \
  "$oidc" "$redirect_uri" "$state" "$challenge"
```

Open the printed URL, sign in, and verify that the `state` in the redirect URL matches `$state`. Copy the one-time `code` from that URL and exchange it in the same shell.

```bash
read -rs -p 'Authorization code: ' code
printf '\n'
ACCESS_TOKEN="$(curl -fsS "$oidc/token" \
  --data-urlencode grant_type=authorization_code \
  --data-urlencode client_id=support-browser \
  --data-urlencode "redirect_uri=$redirect_uri" \
  --data-urlencode "code=$code" \
  --data-urlencode "code_verifier=$verifier" | jq -er '.access_token')"
unset code verifier
```

Save a valid synthetic recording as `fixture.wav` and run the upload example while the token is valid. The demo scenario sets the fixture transcript and expected result.

```bash
upload_key="$(openssl rand -hex 16)"
recorded_at="$(date -u +%FT%TZ)"

accepted="$(curl -fsS "$base_url/api/v1/calls" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Idempotency-Key: $upload_key" \
  -F "recorded_at=$recorded_at" \
  -F 'scenario=multiple_complaints' \
  -F 'audio=@fixture.wav;type=audio/wav')"

call_id="$(jq -er '.call_id' <<<"$accepted")"
curl -fsS "$base_url/api/v1/calls/$call_id/processing-status" \
  -H "Authorization: Bearer $ACCESS_TOKEN" | jq

# Run after processing finishes.
curl -fsS "$base_url/api/v1/tickets?call_id=$call_id" \
  -H "Authorization: Bearer $ACCESS_TOKEN" | jq
```

If a connection fails during upload, retry with the same idempotency key, file, and form values. For versioned mutations, send the current `expected_version`.

</details>

## Run with real AI

The local profile runs Taraneh and Mizan on a Linux host with a compatible NVIDIA driver, pinned model weights, and the [pinned Python ML environment](deploy/local-ml-constraints.txt). Docker workers connect through a Unix socket, and the runner gives each model exclusive use of the GPU in turn.

<details>
<summary>Start the host runner and local AI Compose profile</summary>

In terminal 1, start the runner and leave it running. Set `SUPPORT_ML_HUB` first if your verified Hugging Face model cache is elsewhere.

```bash
export SUPPORT_ML_WORKER_GID="$(id -g)"
support_runtime="/run/user/$(id -u)/support-ai/readme-real"
export SUPPORT_ML_SOCKET_DIR="$support_runtime/socket"

scripts/local_ml_runner.sh \
  --hub "${SUPPORT_ML_HUB:-$HOME/.cache/huggingface/hub}" \
  --project-dir "$support_runtime" \
  --worker-gid "$SUPPORT_ML_WORKER_GID" \
  --gpu-index 0
```

In terminal 2, start a separate Compose project on port `18081` so it can coexist with the demo on `18080`. Build `frontend/dist` first using the two npm commands above.

```bash
export SUPPORT_ML_WORKER_GID="$(id -g)"
export SUPPORT_ML_SOCKET_DIR="/run/user/$(id -u)/support-ai/readme-real/socket"
export SUPPORT_EDGE_PORT=18081

compose=(docker compose)
if ! "${compose[@]}" version >/dev/null 2>&1; then
  compose=(docker-compose)
fi
real_compose=("${compose[@]}" -p support-readme-real
  -f compose.yaml -f compose.frontend.yaml -f compose.local-ml.yaml)

test -S "$SUPPORT_ML_SOCKET_DIR/runner.sock"
"${real_compose[@]}" build api
"${real_compose[@]}" up -d --wait postgres redis rabbitmq keycloak seaweedfs s3 api edge
"${real_compose[@]}" run --rm migrate
"${real_compose[@]}" run --rm --no-deps -e SUPPORT_AI_MOCK_PROVIDERS=true \
  api python -m support_ai.seed
"${real_compose[@]}" --profile pipeline up -d --wait
curl -fsS "http://127.0.0.1:$SUPPORT_EDGE_PORT/health/ready"
```

Open `http://127.0.0.1:18081/` and submit a synthetic recording with intelligible Persian speech. Omit `scenario` if uploading through the API. The local profile runs transcription and classification. With remote export disabled, the extraction and summary stages report that export was withheld and the affected proposal can go to review. Stop the containers with `"${real_compose[@]}" --profile pipeline down`, then stop the host runner.

**To enable GapGPT on a new, organization-authorized deployment**, set `SUPPORT_GAPGPT_KEY_FILE` to the approved private key file and append `-f compose.gapgpt-customer.yaml` after `compose.local-ml.yaml` in the `real_compose` array before startup. The text worker receives the credential and sends transcript text through the restricted provider proxy. The isolated verification harness also has an explicit `--live-ai` mode for the pinned synthetic fixture and a separately authorized request budget.

</details>

## Verification

The local verification record includes **271 backend tests**, **143 frontend tests**, and **18 browser scenarios** across Part 3A and its follow-ups. A separate synthetic call exercised Taraneh, Mizan, and GapGPT end to end.

For host-side checks, use Python `3.12.16` and uv `0.13.10`. Frontend checks use the dependencies installed in the quick start.

```bash
make setup
make lint format-check typecheck
make test-unit test-contract
npm --prefix frontend run typecheck
npm --prefix frontend run test:coverage
```

`make verify` runs the isolated backend regression and coverage gates. The browser workflow runs authenticated Playwright scenarios against an isolated backend with demo AI on a preprovisioned runner. Hosted CI execution remains unverified. [Backend workflow](.github/workflows/verify.yml) · [Browser workflow](.github/workflows/part3a-frontend.yml)

> [!NOTE]
> The current release is for local use. Production mode is disabled. Live CRM and telephony connectors, external notifications, speaker diarization, and speaker-role inference remain outside the current scope.

## Repository guide

| Path                                                       | Contents                                                                                         |
| ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| [`src/support_ai/`](src/support_ai/)                       | REST API, persistence, workflow, workers, and AI providers                                       |
| [`frontend/`](frontend/)                                   | Persian workspace, typed API client, and browser tests                                           |
| [`migrations/`](migrations/) and [`deploy/`](deploy/)      | Database revisions and service configuration                                                     |
| [`tests/`](tests/) and [`scripts/`](scripts/)              | Backend tests and verification tools                                                             |
| [`tools/architecture-studio/`](tools/architecture-studio/) | Local explorer for repository-derived architecture, API contracts, schemas, and change proposals |
