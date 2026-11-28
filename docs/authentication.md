# Development authentication

Keycloak is the OIDC issuer. The application verifies RS256 access tokens against a fixed internal JWKS URL and the exact public issuer. Configure the issuer, audience, and client allowlist using `SUPPORT_AI_OIDC_*`. The local realm supplies the `support-api` audience and five-minute token lifetime.

- The confidential `support-ingest` client uses the client credentials grant. Its service subject needs a local enrollment, the integration role and applicable source grants.
- The browser client uses authorization code with S256 PKCE. The included development admin identity is synthetic. `make seed` creates its application grant once. Set distinct synthetic passwords and client secrets through the Compose env file when creating a test project.
- For provisioned users, a verified Keycloak access token supplies the issuer, subject and client. Send it to `POST /api/v1/users` as a secret field alongside the administrator's separate bearer token and an idempotency key. Application responses leave the JWTs out.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Keycloak
    participant A as FastAPI
    participant DB as PostgreSQL
    C->>K: Authorization code with PKCE or client credentials
    K-->>C: Signed access token
    C->>A: Bearer token through edge Nginx
    A->>K: Fetch configured JWKS on cache miss
    A->>DB: Resolve active issuer and subject, roles and scopes
    A-->>C: Authorized projection or safe error
```

The verifier bounds token length, JWKS size, request timeout and key-cache lifetime. Unknown key IDs use single-flight refresh with a cooldown. A known key can tolerate a short retrieval outage within the stale window. An inactive local account is denied even with a valid token. The development edge excludes Keycloak administration and management endpoints.

The live rotation suite uses a temporary Keycloak service account in the generated verification project. With that project's Keycloak stopped, use the upstream `bootstrap-admin service` command with the same database configuration and a secret passed through an environment variable. Restore Keycloak, then pass the ephemeral credential as `SUPPORT_TEST_KEYCLOAK_ADMIN_SECRET` for the test. The test creates and removes a signing-key component inside the isolated realm. Keep this credential scoped to its test project. [Keycloak bootstrap documentation](https://www.keycloak.org/server/bootstrap-admin-recovery)
