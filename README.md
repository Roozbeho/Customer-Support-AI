# Customer Support AI · Part 1

A CPU-only backend for Persian support calls. The approved plan is being implemented in stages. All milestones through **M14** passed the prior local verification. The independent review fixes passed a fresh local verification run. Follow the [implementation progress](docs/implementation-progress.md) for live infrastructure results and outstanding gates.

Part 1 uses synthetic inputs and fixture-driven AI providers. Use generated recordings and development identities. Production mode is disabled in this implementation.

## Local bootstrap

Use Python 3.12.16 and uv 0.13.10.

```sh
uv python install 3.12.16
make setup
make lint format-check typecheck
make test PYTEST_ARGS='-m m01'
uv run --locked python -m support_ai
```

The local server listens at `http://127.0.0.1:8000`. Use `GET /health/live` for liveness and `GET /openapi.json` for the OpenAPI schema. Readiness returns 503 until PostgreSQL is reachable and Alembic is at the required revision. Copy `.env.example` to `.env` to set local application options. Environment variables use the `SUPPORT_AI_` prefix.

## Infrastructure qualification

Use an isolated Docker runner. The Compose CLI plugin is the default. To use the standalone binary, pass `COMPOSE=docker-compose`. Development Compose publishes only the loopback Nginx listener at port 18080 by default. Storage and identity administration stay on private networks.

See [deployment](docs/deployment.md) for how to run the M2 qualification. Use `make migrate seed` to apply the schema and load the synthetic catalog, then `make up STACK=pipeline` to start workers, the publisher and maintenance. The [API reference](docs/api-reference.md) describes authenticated registration, processing status, reprocessing, tickets and reviews.

## Project documents

- [Specification](docs/part1-specification.md), [architecture](docs/architecture.md), [architecture decisions](docs/architecture-decisions.md) and [independent architecture review](docs/architecture-review.md).
- [Approved implementation plan](docs/implementation-plan.md), [test plan](docs/test-plan.md), [progress](docs/implementation-progress.md), [verification report](docs/final-verification-report.md) and [open inputs](docs/user-inputs-required.md).
- [Historical planning proposal](docs/planning-output.md) and [future provider interfaces](docs/part2-integration-guide.md).

## Upload a synthetic call

Use the local Keycloak authorization-code flow with PKCE to obtain a browser token. The bootstrap administrator is `synthetic-admin` in the configured development realm. See the [authentication setup](docs/authentication.md) for client, realm and provisioning details. Configure test secrets outside Git.

```sh
curl -fsS http://127.0.0.1:18080/api/v1/calls \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Idempotency-Key: $(uuidgen)" \
  -F 'recorded_at=2026-11-27T12:00:00Z' \
  -F 'scenario=single_logistics' \
  -F 'audio=@fixture.wav;type=audio/wav'
```

Use the returned `Location` to inspect processing and `GET /api/v1/tickets?call_id=<id>` to find the ticket. See the [mock scenarios](docs/mock-ai-providers.md) and [API reference](docs/api-reference.md).

Run `make clean-gate` for a synthetic Compose verification run or see the [testing guide](docs/testing.md) for the dedicated test targets.
