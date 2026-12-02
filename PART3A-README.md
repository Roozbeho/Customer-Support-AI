# Customer Support AI — Part 3A: Frontend & User Experience

English coding-agent instruction pack. Part 1 (backend/infra) and Part 2 (real AI providers) are assumed completed and accepted by the user. Verify that assumption against local Git and recorded verification. This pack is a specification, not application code. It does not assert that any proposed endpoint or role already exists.

## Install the pack

Extract the archive into the existing repository root, not into a nested directory. Preserve the existing `AGENTS.md`, README, Part 1/2 plans, logs and evidence. The addendum is separate; merge its rules into the root AGENTS.md only after approval, without dropping prior rules. Never overwrite an existing progress file or plan containing work; merge it. Work on a dedicated branch from the verified Part 2 baseline (for example `feature/part3a-frontend`). Do not push. Check the baseline/tag, clean working tree or explicitly account for existing user changes; never reset them.

## Sequence (each role reads its named prompt)

| Order | Prompt | Suggested mode / effort |
|---|---|---|
| 1 | `prompts/part3a/01-planning.md` | Plan / High |
| 2 | `prompts/part3a/02-save-planning-docs.md` | Agent / Light, only if not saved in Plan mode |
| 3 | `prompts/part3a/03-independent-plan-review.md` | New session, Plan / High |
| 4 | `prompts/part3a/04-approve-save-commit-plan.md` | Agent / Light or Medium, only after user approval |
| 5 | `prompts/part3a/05-implementation.md` | New session, Agent / Medium |
| 6 | `prompts/part3a/06-resume-after-checkpoint.md` | Same session or new session if necessary, Agent / Medium |
| 7 | `prompts/part3a/07-independent-code-review.md` | New session, Agent / High |
| 8 | `prompts/part3a/08-fixes-final-verification.md` | Implementer, Agent / Medium |
| 9 | `prompts/part3a/09-final-commit.md` | Agent / Light, after acceptance |

Use the available capable coding model (e.g. Sol 6.2 if available) and effort settings. Effort names may vary. Each prompt is self-contained with references. You can simply instruct Codex to read and follow the selected file. Do not send all prompts at once. In Plan mode, if writing is unavailable, use prompt 02 to persist the actual plan and prompt 04 to persist reviewed changes. If an independent session uses a separate worktree, ensure it sees the same candidate commit or explicitly shared patch; never assume uncommitted changes exist in another worktree. Read-only review can use the current working tree in the same repository.

## Non-negotiable download checkpoint

Any **new file or combined acquisition/install exceeding 200 MB (200,000,000 bytes)**, or likely to exceed it with unknown transfer size, requires a manual user checkpoint BEFORE any prohibited transfer. This covers npm transitive packages, browser binaries, fonts, containers, OS packages and test assets. All Torch/CUDA stack and model-weight downloads are user-run regardless of size. Batch known missing assets, provide exact reproducible commands, pinned versions, cache paths, expected bytes, checks and disk requirements; persist progress and stop. User executes commands and confirms; then follow prompt 06 and verify local assets. No automatic download workaround. Reuse compatible installed assets.

## Scope and outputs

Build a Persian RTL, responsive desktop-first React/TypeScript application using the existing FastAPI, Keycloak, and database/worker contracts. Use Ant Design components and a custom coherent design, not an entire dashboard template. Complete only essential supporting API changes, with authorization and regression tests. No real CRM/call-center integration, SLA engine, notification delivery system, production cluster, or new AI model training in this phase. Basic business overview/analytics and role-specific workflows are included. Optional UI conveniences must not delay core functionality.

Required reading: `AGENTS-PART3A-ADDENDUM.md`, `docs/part3a/01-scope-and-acceptance.md` through `08-progress-and-handoff.md`. Existing plans and actual code are authoritative for implemented behavior; do not blindly copy illustrative endpoint names, roles or statuses. Review contradictions and record approved decisions. No automatic paid GapGPT calls. A real paid check that becomes genuinely necessary requires fresh authorization; Part 2 budget is not renewed.

Generated planning files (NOT supplied as fake completed plans): `docs/part3a/implementation-plan.md`, `architecture-decisions.md`, `repository-map.md`, `api-contract-map.md`, `ui-design-plan.md`, `user-inputs-required.md`, `architecture-review.md`. Generated after implementation: `code-review.md`, `final-verification-report.md`. Keep `08-progress-and-handoff.md` current. All paths relative to repository root.

## Run the workspace locally

Use Node 26.7.0, npm 11.19.0, the locked Python environment, and the pinned
Compose images. Review the Part 3A acquisition ledger before warming a new
machine. The commands below assume the verified npm cache and Compose images
are local. Use the existing synthetic environment and mock provider binding.

```bash
export SUPPORT_LIBRARY_REGISTRY=public.ecr.aws/docker/library
export SUPPORT_KEYCLOAK_IMAGE=support-m02-keycloak:26.8.2-75b5c435a83b
export UV_OFFLINE=1 UV_NO_SYNC=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1

npm --prefix frontend ci --offline --no-audit --no-fund --cache "$HOME/.npm/part3a"
npm --prefix frontend run build

support_frontend_compose='docker-compose -f compose.yaml -f compose.frontend.yaml'
make build COMPOSE="$support_frontend_compose"
make up COMPOSE="$support_frontend_compose" STACK=infra
make migrate COMPOSE="$support_frontend_compose"
make seed COMPOSE="$support_frontend_compose"
make up COMPOSE="$support_frontend_compose" STACK=pipeline
```

Open `http://127.0.0.1:18080/` and sign in with the locally configured synthetic
`synthetic-admin` identity. Credentials come from the existing Keycloak realm
configuration and the `SUPPORT_BROWSER_PASSWORD` environment setting. Adjust
`SUPPORT_EDGE_PORT` consistently for the edge, issuer and SPA callback. The
frontend reads the selected realm from `/workspace-config.json`. Development
watch builds use `npm --prefix frontend run watch` with the same edge and origin.
Stop the stack with `make down COMPOSE="$support_frontend_compose"`, which leaves
its volumes in place.

### Add callbacks to an existing development realm

Keycloak imports the updated client for newly initialized realms. For an
existing realm, an authorized administrator updates the existing public
`support-browser` client in the Keycloak Admin Console or with an already
authenticated `kcadm.sh`. Keep the API Docs and Postman redirect entries, the
audience mapper and PKCE S256. Add the exact `/auth/callback` redirect,
the exact origin to Web Origins, and the exact `/signed-out` post-logout redirect.

Run this example with an authorized `kcadm.sh` session targeting the existing
local realm. It generates an idempotent partial update from the current client.

```bash
support_realm=support-dev
support_origin=http://127.0.0.1:18080
support_client_id=$(kcadm.sh get clients -r "$support_realm" -q clientId=support-browser |
  .venv/bin/python -c 'import json,sys; [client]=json.load(sys.stdin); print(client["id"])')
support_client_patch=$(mktemp)
kcadm.sh get "clients/$support_client_id" -r "$support_realm" |
  .venv/bin/python scripts/part3a_keycloak_client.py "$support_origin" > "$support_client_patch"
kcadm.sh update "clients/$support_client_id" -r "$support_realm" -f "$support_client_patch"
rm -f -- "$support_client_patch"
```

Use the same loopback host when resolving redirect errors. A signed-in Keycloak
account also needs an active app identity in PostgreSQL. A 403 after login
indicates denied application access. A generic microphone permission prompt
should never appear for an uploaded file. If the browser cannot decode an
original recording, use the authorized transcript and evidence view.

## Focused browser verification

With the locked, built SPA and cached Chromium at
`~/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome`, run the isolated
browser gate. It provisions synthetic identities, certificate-free loopback
OIDC, storage, broker and mock workers and saves redacted local evidence.

```bash
.venv/bin/python scripts/isolated_gate.py --compose docker-compose --offline-build --frontend-e2e
```

The current host's cached-runtime diagnostic and canonical offline build status
are recorded in the handoff. The isolated test project tears down its containers
and networks. Browser tests use Playwright 1.62.1 and never install a browser
implicitly. The app preserves established worker/provider bindings. External
identity administration, CRM, telephony, notifications, and standalone ticket
notes use their separately planned workflows.

### Canonical network-disabled API build

The Part 3A isolated gate selects the tracked `offline` target in
`Dockerfile`. It validates the local pinned Python and uv images, the reviewed
FFmpeg dependency-only image ID and architecture, and the complete UV cache
fingerprint before building with `--network none` and `--pull=false`. The
target packages the current source against `uv.lock` with pinned uv and runs
as the existing unprivileged user. The usual runtime target remains the
default for the original infrastructure workflow.

The default UV cache is the recovered
`artifacts/part3a/independent-uv-runtime.cCYQR9`. A preprovisioned runner can
set `SUPPORT_OFFLINE_UV_CACHE` to the same cache at another location. The
reviewed local FFmpeg dependency image is
`support-ai-ffmpeg-deps:7.1.5-deb13-linux-amd64`. See the review's acquisition
checkpoint before provisioning a cold machine. If recreating the FFmpeg
dependency image from the existing verified Docker cache, use the tracked
`ffmpeg-deps` target with the pinned Python base and the review's closed-proxy
arguments. The byte and digest checks in the gate apply to the build inputs.
