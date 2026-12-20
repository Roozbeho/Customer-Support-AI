# Customer Support AI

**Turn recorded Persian support calls into evidence-backed tickets.**

Customer Support AI is a workspace for support teams that receive customer complaints by phone. Operators upload a recording, then follow it from transcription through review and departmental resolution. A ticket links back to the exact passage that supports it, so the receiving team can see what the customer reported and where it came from.

[What it does](#what-it-does) · [Who uses it](#who-uses-it) · [Run with Docker](#run-with-docker) · [API](#api) · [Architecture](#architecture) · [AI pipeline](#ai-pipeline) · [Documentation](#documentation)

## What it does

A customer calls because an order arrived late and a refund is still missing. One recording can produce **two separate issues**. Logistics gets the delivery issue, finance gets the refund issue, and each team sees the excerpt relevant to its own ticket. If the evidence for the refund is unclear, the system sends that proposal to a reviewer. A call with no complaint can finish without creating a ticket.

```mermaid
flowchart LR
    Audio["Recorded Persian call"] --> Text["Timed transcript"]
    Text --> Classify["Classify the call"]
    Text --> Extract["Extract complaints and evidence"]
    Classify --> Decision{"Evaluate evidence and routing"}
    Extract --> Decision
    Decision -->|Supported issue| Ticket["Department ticket"]
    Decision -->|Uncertain proposal| Review["Human review"]
    Decision -->|No complaint| Complete["Complete without a ticket"]
    Review -->|Approved issue| Ticket
```

| Capability | What you can do |
| --- | --- |
| **Call intake and playback** | Upload WAV, MP3, OGG, FLAC, or M4A. Follow processing after closing or reloading the page. Reopen the original recording and seek to a cited passage when you have recording access. |
| **Processing controls** | Inspect the stage timeline and previous runs. Authorized operators can cancel eligible jobs, retry failures, or start a fresh run against the original recording. |
| **Persian transcript and summary** | Read a timestamped transcript and, when available, a short summary of the selected run. Inspect the original wording behind a complaint. |
| **AI result inspection** | See call-level classification, complaint-level department alignment, review reasons, and model metadata where available and permitted. |
| **Complaint review** | Assign uncertain proposals to a reviewer. Confirm, correct, or reject a proposal, or link it to an existing issue where permitted. Corrections retain their revision history. |
| **Ticket routing and resolution** | Route an issue to a primary department and involve supporting departments. Assign an eligible owner, manage priority and status, and inspect transition history. |
| **Operations and reporting** | Filter calls and tickets, work from a departmental queue, and track call volume and case status by date and authorized department. |
| **Administration and audit** | Maintain departments, customer records, and versioned routing policies. Manage application access through authorized API operations and inspect audited activity. |

## Who uses it

- **Support managers** oversee calls and processing, assign reviews, and manage department routing and ticket priorities.
- **Assigned reviewers** compare a proposed complaint with its original evidence and resolve the cases assigned to them.
- **Department teams** work their own queues. Primary teams handle assignment and resolution according to role, while supporting teams can view work in scope.
- **Integration developers** can register recordings and check processing through a source-scoped API client. Live telephony and CRM connectors are outside the current scope.

The browser workspace is built for Persian operators. It uses right-to-left navigation, localized dates and counts, and a desktop layout that stacks on mobile. Evidence, transcript, and playback are grouped on the call page. Analytics include table equivalents for charts.

## Run with Docker

### Full application with demo AI

Use this mode to try the full workspace on CPU with deterministic Persian fixtures. Docker Compose runs Nginx, FastAPI, Keycloak, PostgreSQL, SeaweedFS, Redis, RabbitMQ, the outbox publisher, all Celery workers, and maintenance. Build the React workspace on the host with Node.js `26.7.0` and npm `11.19.0`. Nginx serves the compiled files from `frontend/dist`. You also need Linux, Docker Engine, and Docker Compose. First-time setup may fetch dependencies and pinned images.

Run these commands in Bash from the repository root:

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

Open the workspace at **`http://127.0.0.1:18080/`**. Sign in as `synthetic-admin` in the default `support-dev` realm. The isolated development configuration uses `synthetic-browser-only` unless `SUPPORT_BROWSER_PASSWORD` is set. Open **Calls** (تماس‌ها), select **Upload call** (بارگذاری تماس), and submit a valid synthetic recording with its recording time. The default fixture generates a logistics complaint and ticket.

| Task | Where to go |
| --- | --- |
| Try a multi-issue call or a case requiring review | Use `multiple_complaints` or `low_confidence` in the [API demo](#api). |
| Use an existing Keycloak realm | Match the `support-browser` callback, web origin, and logout settings to your workspace URL. See the [realm template](deploy/support-realm.json). |
| Change the port, realm, or project settings | Set `SUPPORT_EDGE_PORT` or `SUPPORT_REALM` for Compose. See [`.env.example`](.env.example) for application settings. |
| Inspect logs | Run `"${demo_compose[@]}" --profile pipeline logs --tail=100`. |
| Stop the demo | Run `"${demo_compose[@]}" --profile pipeline down`. Named data volumes are preserved. |

For host GPU inference and the optional GapGPT integration, follow [Run with real AI](#run-with-real-ai).

## API

Swagger UI is at `http://127.0.0.1:18080/docs` and the machine-readable contract is at `/openapi.json`. Business endpoints use `/api/v1`. To obtain a local bearer token for the demo, use the seeded Keycloak account and the public `support-browser` client with authorization code and S256 PKCE. The steps below use Bash, `curl`, `jq`, and OpenSSL.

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

Upload returns `202 Accepted` once the recording and initial job are registered durably. To retry the same upload after a connection failure, reuse its key, file and form values. Versioned mutations use the current `expected_version`. Swagger UI shows the available endpoints and request schemas. The `low_confidence` fixture exercises human review, and `no_complaint` completes without creating a ticket.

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

| Layer | Design |
| --- | --- |
| **Browser and edge** | React, TypeScript, Vite, and Ant Design. Nginx serves the workspace and proxies API and OIDC traffic. |
| **Application and identity** | FastAPI and Pydantic expose the REST API. Keycloak handles sign-in. Application roles and resource grants are checked server-side against PostgreSQL. |
| **Data and media** | PostgreSQL, SQLAlchemy, and Alembic hold jobs, policies, transcripts, evidence, and ticket history. Private SeaweedFS stores original audio through an S3-compatible gateway. |
| **Background work** | A transactional outbox dispatches to RabbitMQ and Celery. Stage leases, fencing, and stable issue IDs guard against duplicate effects. Redis supports temporary controls such as upload admission and playback grants. |
| **Operations** | Docker Compose runs the local stack. Structured logs carry correlation IDs and the internal API exposes Prometheus metrics. |

Classification and complaint extraction each read the same original transcript. Routing uses validated evidence and a pinned policy. Reprocessing creates a new run over the original recording and preserves previous results.

## AI pipeline

```mermaid
flowchart TD
    Audio["Original Persian recording"] --> ASR["1. ASR: Taraneh-WLarge"]
    ASR --> Transcript["Original transcript with timed segments"]
    Transcript --> Mizan["2A. First decision: Mizan-v3-3B"]
    Transcript --> Qwen["2B. LLM: Qwen via GapGPT"]
    Qwen --> Validate["3. Validate evidence and save the LLM result"]
    Validate --> Summary["Call highlights in the workspace"]
    Validate --> Align["Complaint evidence and department alignment"]
    Mizan --> Align
    Align -->|When a separate decision is needed| Reclassify["4. Mizan: second pass on complaint evidence"]
    Align -->|When the initial decision applies| Policy["5. Apply the pinned routing policy"]
    Reclassify --> Policy
    Policy --> Outcome["Department ticket, human review, or no ticket"]
```

| Stage | Model | What it does |
| --- | --- | --- |
| **1. Automatic speech recognition (ASR)** | **Taraneh-WLarge**, local host runtime | Converts the Persian recording to text with segment IDs and audio timings. Operators can use those timings to verify an excerpt against the original recording. |
| **2A. First decision model** | **Nimruz/Mizan-v3-3B**, native **SystemOne** head | Classifies the whole call against the departments in the run's policy and produces a decision and model scores. It runs locally on CUDA with INT4 NF4 double quantization. |
| **2B. Large language model (LLM)** | **Qwen `qwen3.6-35b-a3b`**, served by **GapGPT** | Extracts structured complaints, requested actions and supporting excerpts, plus whole-call highlights. The saved response supplies both complaint extraction and the summary. |
| **4. Complaint-level decision, when needed** | **Mizan-v3-3B** again | Evaluates the original evidence for each relevant complaint, for example when separate issues need different departments or the initial decision is uncertain. |

**What happens after the LLM?** The backend validates the response schema and checks that every cited excerpt matches the original transcript. It saves the valid results, runs complaint-level alignment where needed, and applies the versioned routing policy. Supported issues can become department tickets. Conflicting results, unsupported evidence, and uncertain decisions can go to human review. A call without a complaint can still have a summary.

Both the first Mizan decision and the LLM extraction read the original transcript independently. The summary is for the operator, and routing uses classification, validated evidence, and policy. The workspace exposes selected-run results and model provenance. Speaker diarization and speaker-role inference are outside the current implementation.

### Run with real AI

Use the same application containers and frontend build as the [demo](#full-application-with-demo-ai). The supported real profile runs Taraneh and Mizan **on the Linux host**. Docker workers reach them through a Unix socket, and the runner serializes model use of the GPU. The commands below assume a compatible NVIDIA driver, the pinned model weights, and a host Python ML environment with the [recorded dependency versions](deploy/local-ml-constraints.txt).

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

## Testing and project status

For host-side checks use Python `3.12.16` and uv `0.13.10`. The frontend commands assume the locked dependencies from the demo setup are installed.

```bash
make setup
make lint format-check typecheck
make test-unit test-contract
npm --prefix frontend run typecheck
npm --prefix frontend run test:coverage
```

`make verify` runs the isolated backend regression and coverage gates. The [browser CI configuration](.github/workflows/part3a-frontend.yml) shows how the authenticated Playwright suite runs against an isolated real backend with demo AI. Recorded local verification includes **271 backend tests**, **143 frontend tests**, and **18 browser scenarios** across Part 3A acceptance and its summary follow-up. Real AI was also exercised separately with a synthetic call.

The local release covers the backend, AI integrations, and Persian workspace. Production mode is disabled. Hosted CI execution, live integration connectors, external notification delivery, and production qualification remain outside the locally verified scope.

## Repository guide

| Path | Contents |
| --- | --- |
| [`src/support_ai/`](src/support_ai/) | API, durable registration, workflow, workers, and AI providers |
| [`frontend/`](frontend/) | Workspace, typed API client, and browser tests |
| [`migrations/`](migrations/) and [`deploy/`](deploy/) | Database revisions and service configuration |
| [`tests/`](tests/) and [`scripts/`](scripts/) | Backend tests and verification tools |
| [`tools/architecture-studio/`](tools/architecture-studio/) | Local explorer for repository-derived architecture, API contracts, schemas, and change proposals |

## Documentation

The full project documentation will be published soon. In the meantime, this README covers local setup, architecture, Docker, and the AI pipeline. Run the application to browse the API contract at `/docs` or download it from `/openapi.json`.
