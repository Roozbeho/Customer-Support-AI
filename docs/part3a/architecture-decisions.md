# Part 3A · Architecture decisions

**APPROVED — READY FOR IMPLEMENTATION**

| Draft decision | Rationale and alternatives considered |
|---|---|
| Same-origin SPA on the current edge | A host Vite build mounted read-only into pinned Nginx reuses the established issuer, proxy, and network boundaries. It avoids a second edge, Node runtime image, and development CORS credentials. Use the same overlay with `vite build --watch` for local development. |
| Existing OIDC client and application grants | Reuse `support-browser` with its existing public code flow, S256 PKCE and `support-api` audience mapper. Add exact `${SUPPORT_ORIGIN}/auth/callback` redirect, `${SUPPORT_ORIGIN}` web origin, and exact `${SUPPORT_ORIGIN}/signed-out` post-logout redirect. Keep existing client bindings, redirects and PostgreSQL grants. Document idempotent client provisioning for an already imported realm. |
| In-memory SPA identity | Initialize `keycloak-js` once before mounting privileged routes. Use standard code flow, state and nonce, and top-level SSO restoration on reload with the login iframe disabled. Save only a one-use, validated relative return route for the redirect, discard it on consumption or expiry, and reject external destinations. Share refresh requests, refresh at 30 seconds remaining, and allow at most one authenticated retry for safe reads. Bootstrap and refresh application grants from `/users/me`. On logout or account change cancel requests, clear QueryClient and UI/media state, and terminate the Keycloak session. A same-origin logout event may notify other tabs without credentials or resource IDs. [Keycloak adapter](https://www.keycloak.org/securing-apps/javascript-adapter) |
| Native playback with short-lived media-only cookies | The existing recording stream requires a bearer header and supports ranges. `<audio>` needs native seeking. Use a random opaque, call-scoped cookie to bridge this single resource, backed by an expiring Redis lookup and a current PostgreSQL authorization check on every retrieval. Direct bearer clients retain the existing streaming contract. Whole-recording blobs and token-bearing URLs would introduce memory or credential exposure concerns. |
| Scoped read projections; existing domain commands | Reuse `department_scope`, `ticket_query`, `complaint_query`, `review_query`, and existing command validators, version checks, and transaction boundaries. Projection options and displayed capabilities are advisory. Commands continue to check current permissions and state under lock. Keep department views to their ticket and approved evidence scope. |
| Reviewer privacy and escalation | An assigned reviewer works from the currently authorized evidence excerpts. They can correct within those originals when sufficient. A support manager handles fresh evidence selection from the full transcript, absent evidence, and operations that need visibility across a call. Validate reviewer corrections against the available verified excerpt ranges under lock. Preserve manager-only `distinct` issue decisions, and the loss of assigned-review access when it closes. |
| Server aggregation with explicit dates | Aggregate the same scoped records the lists can return, using current assignments and a declared date basis. Use additive reads on the current schema. Existing transition reasons serve as resolution notes where history policy exposes them. Standalone notes, a separate feedback store, and advanced analytics go into the Part 3B handoff. |
| Real browser gate with cached Chromium | Pin the matching Playwright release and use the verified full Chromium binary locally through `executablePath`. Reuse the current infrastructure harness. Browser fixtures stay synthetic, with actual Keycloak and workers. A separate integrated browser job proves the candidate deployed through the edge. [Playwright BrowserType](https://playwright.dev/docs/api/class-browsertype) |

The [approved review](architecture-review.md) defines media renewal and revocation, keyed review receipts, upload reconciliation, scope parity and edge compatibility.

The browser gate reproduced 429 responses when SPA chunks and Keycloak static
resources shared the existing API and authentication rate bucket. The edge now
gives those static paths their own bounded bucket. The existing limit still
applies to API and identity protocol requests. The server still returns explicit
errors for unknown or private service routes.

For combined department and reviewer roles, the complaint list and complaint
aggregate use the existing union of department-approved evidence and assigned
review evidence. The ticket workload, ticket counts and department drill-downs
retain the active ticket department predicates. A selected department applies
its own active assignment filter in addition to the complaint grant predicate.
Legacy ticket identifiers remain in the existing response. A supporting
department receives no full recording link or assignee display name.

Upload abandonment is serialized with reservation and finalization under the
existing capacity lock. An accepted operation returns its original receipt and
a live lease returns an in-progress result. An absent or expired operation
records an actor-scoped fence in the existing idempotency table. The browser
releases its old reference only after it observes the receipt or the fence.
Existing manual and integration upload contracts still accept their previous
reference formats.

The reviewed amendment adds bounded history reads beside the established
collections and makes compact workspaces opt-in. The new reads use existing
indexes and a single PostgreSQL snapshot for each request. The cursor identifies
the position within the current parent, grants and sort. Each request authorizes
the parent again. No schema migration was introduced.

Same-origin logout notifications use the Keycloak issuer, subject and session
ID to target tabs in the same login. The receiving tab clears its workspace
and releases each player. A bounded cleanup uses the captured bearer to delete
the Redis grant through the authorized media endpoint. The token-bound expiry
covers cleanup interrupted by navigation or loss of connectivity. Recorded
grants include the verified session ID when the bearer has one.
