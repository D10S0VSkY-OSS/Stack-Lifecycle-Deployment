# Stack Lifecycle Deployment - developer workflow
#
# Fast local loop: run infra (postgres/redis/rabbit/mongo) in Docker, run the service
# you are working on natively with `uv` + hot reload. pyproject.toml + uv.lock
# are the single source of truth for dependencies.
#
# Quickstart:
#   make install        # sync every service venv (uv)
#   make infra          # start postgres + redis + rabbit + mongo in Docker
#   make run-api        # run the API natively with --reload (needs `make infra`)
#   make lint test      # quality gate

SERVICES := sld-api-backend sld-remote-state
# Merge a local docker-compose.override.yml automatically when present
# (e.g. corporate CA bundle for TLS-inspection networks). It is gitignored.
COMPOSE_FILE     := play-with-sld/docker/docker-compose.dev.yml
COMPOSE_OVERRIDE := $(wildcard play-with-sld/docker/docker-compose.override.yml)
COMPOSE  := docker compose -f $(COMPOSE_FILE) $(if $(COMPOSE_OVERRIDE),-f $(COMPOSE_OVERRIDE),)
UV       := uv

.DEFAULT_GOAL := help

.PHONY: help
help: ## Show this help
	@grep -hE '^[a-zA-Z0-9_.-]+:.*## ' $(MAKEFILE_LIST) \
		| awk -F':.*## ' '{printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ---------------------------------------------------------------------------
# Dependencies / tooling (per service, uv-driven)
# ---------------------------------------------------------------------------
.PHONY: install
install: ## uv sync (with dev deps) for every service
	@for s in $(SERVICES); do echo ">> $$s"; (cd $$s && $(UV) sync --extra dev) || exit 1; done

.PHONY: lock
lock: ## Refresh uv.lock for every service
	@for s in $(SERVICES); do echo ">> $$s"; (cd $$s && $(UV) lock) || exit 1; done

.PHONY: lint
lint: ## ruff check for every service
	@for s in $(SERVICES); do echo ">> $$s"; (cd $$s && $(UV) run ruff check .) || exit 1; done

.PHONY: format
format: ## ruff format for every service
	@for s in $(SERVICES); do echo ">> $$s"; (cd $$s && $(UV) run ruff format .) || exit 1; done

.PHONY: format-check
format-check: ## ruff format --check for every service
	@for s in $(SERVICES); do echo ">> $$s"; (cd $$s && $(UV) run ruff format --check .) || exit 1; done

.PHONY: test
test: ## Run unit tests (api-backend)
	@cd sld-api-backend && $(UV) run pytest

# ---------------------------------------------------------------------------
# Infrastructure / full stack (Docker)
# ---------------------------------------------------------------------------
.PHONY: infra
infra: ## Start backing services only (postgres, redis, rabbit, mongo)
	$(COMPOSE) up -d pgdb redis rabbit mongodb

.PHONY: infra-down
infra-down: ## Stop backing services
	$(COMPOSE) stop pgdb redis rabbit mongodb

.PHONY: up
up: ## Build + start the full dev stack in Docker
	$(COMPOSE) up -d --build

.PHONY: down
down: ## Stop the full dev stack
	$(COMPOSE) down

.PHONY: build
build: ## Build all service images
	$(COMPOSE) build

.PHONY: logs
logs: ## Tail logs of the full dev stack
	$(COMPOSE) logs -f

# ---------------------------------------------------------------------------
# Run a single service natively (fast reload). Requires `make infra` first.
# Each target loads <service>/.env (copy from .env.example and adjust hosts).
# ---------------------------------------------------------------------------
.PHONY: run-api
run-api: ## Run the API natively with --reload (port 8000)
	cd sld-api-backend && $(UV) run --env-file .env uvicorn main:app --reload --host 127.0.0.1 --port 8000

.PHONY: run-worker
run-worker: ## Run the Celery worker natively
	cd sld-worker && $(UV) run --env-file .env celery \
		--app src.worker.tasks.terraform_worker worker --loglevel=info -E -Q any,squad,squad1,squad2

.PHONY: run-remote-state
run-remote-state: ## Run remote-state natively with --reload (port 8080)
	cd sld-remote-state && $(UV) run --env-file .env uvicorn main:app --reload --host 127.0.0.1 --port 8080

.PHONY: run-schedule
run-schedule: ## Run the schedule dispatcher (Celery beat + its worker) natively
	cd sld-api-backend && $(UV) run --env-file .env celery -A src.scheduler.infrastructure.beat worker -B -Q sld-schedules -c 1
