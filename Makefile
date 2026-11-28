UV ?= uv
PYTEST_ARGS ?=
VERIFY_ARGS ?=
COMPOSE ?= docker compose

.PHONY: setup lint format format-check typecheck test test-unit test-api coverage

setup:
	$(UV) --version
	$(UV) sync --locked

lint:
	$(UV) run --locked ruff check .

format:
	$(UV) run --locked ruff format .

format-check:
	$(UV) run --locked ruff format --check .

typecheck:
	$(UV) run --locked mypy

test:
	$(UV) run --locked pytest $(PYTEST_ARGS)

test-unit test-api:
	$(UV) run --locked pytest -m $(@:test-%=%) $(PYTEST_ARGS)

coverage:
	$(UV) run --locked pytest --cov=support_ai --cov-branch --cov-report=term-missing $(PYTEST_ARGS)

STACK ?= infra
INFRA_SERVICES = postgres redis rabbitmq keycloak seaweedfs s3 api edge
PIPELINE_SERVICES = publisher worker-audio worker-text worker-routing maintenance
EDGE_URL ?= http://127.0.0.1:18080

.PHONY: build up down restart logs health test-integration

build:
	$(COMPOSE) build api

up:
	$(COMPOSE) up -d --wait $(INFRA_SERVICES) $(if $(filter pipeline,$(STACK)),$(PIPELINE_SERVICES))

down:
	$(COMPOSE) down

restart:
	$(COMPOSE) restart

logs:
	$(COMPOSE) logs --tail=100

health:
	$(UV) run --locked python -c 'import httpx; response = httpx.get("$(EDGE_URL)/health/live", timeout=5, trust_env=False); response.raise_for_status(); print(response.json())'

test-integration:
	$(UV) run --locked pytest -m integration $(PYTEST_ARGS)

.PHONY: migrate

migrate:
	$(COMPOSE) run --rm migrate

.PHONY: seed test-security
seed:
	$(COMPOSE) run --rm --no-deps api python -m support_ai.seed

test-security:
	$(UV) run --locked pytest -m security $(PYTEST_ARGS)

.PHONY: test-contract
test-contract:
	$(UV) run --locked pytest -m contract $(PYTEST_ARGS)

.PHONY: test-resilience test-e2e smoke-test clean-gate
test-resilience test-e2e:
	$(UV) run --locked pytest -m $(@:test-%=%) $(PYTEST_ARGS)

smoke-test:
	$(UV) run --locked pytest -m e15 $(PYTEST_ARGS)

clean-gate:
	$(UV) run --locked python scripts/isolated_gate.py --compose "$(COMPOSE)" $(PYTEST_ARGS)

.PHONY: verify
verify: lint format-check typecheck
	$(UV) run --locked python scripts/isolated_gate.py --compose "$(COMPOSE)" --coverage $(VERIFY_ARGS)
