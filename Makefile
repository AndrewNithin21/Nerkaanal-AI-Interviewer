# Nerkaanal AI — developer commands.
# Requires: uv, pnpm, Docker. On Windows, run from Git Bash (recipes use POSIX sh).

COMPOSE := docker compose -f infra/docker-compose.yml
PY_SRC  := packages/core/src apps/api/src apps/agent/src packages/core/tests apps/api/tests

.DEFAULT_GOAL := help
.PHONY: help install infra-up infra-down migrate gen-client api web dev test lint typecheck format check

help: ## List available commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-12s %s\n", $$1, $$2}'

install: ## Install Python + JS dependencies and git hooks
	uv sync
	pnpm install
	uv run pre-commit install --install-hooks --hook-type pre-commit --hook-type commit-msg

infra-up: ## Start Postgres, Redis, SeaweedFS (S3) and LiveKit (waits for health checks)
	$(COMPOSE) up -d --wait

infra-down: ## Stop local infrastructure (data volumes are kept)
	$(COMPOSE) down

migrate: ## Apply database migrations
	uv run alembic -c apps/api/alembic.ini upgrade head

gen-client: ## Regenerate openapi.json and the typed web client
	uv run python -m nerkaanal_api.openapi
	pnpm --filter web gen-client

api: ## Run the API with hot reload on :8000
	uv run uvicorn nerkaanal_api.main:create_app --factory --reload --port 8000

web: ## Run the web app on :3000
	pnpm --filter web dev

dev: infra-up migrate ## Start infrastructure, migrate, then the API and web app together
	$(MAKE) -j2 api web

test: ## Run all tests (pytest + Vitest). Needs Docker for Postgres and Redis
	uv run pytest --cov=nerkaanal_core --cov=nerkaanal_api --cov-report=term-missing
	pnpm --filter web test

lint: ## Lint and check formatting (Ruff, ESLint, Prettier)
	uv run ruff check .
	uv run ruff format --check .
	pnpm --filter web lint
	pnpm --filter web format:check

typecheck: ## Type-check (mypy strict, tsc)
	uv run mypy $(PY_SRC)
	pnpm --filter web typecheck

format: ## Auto-format Python and web code
	uv run ruff check --fix .
	uv run ruff format .
	pnpm --filter web format

check: lint typecheck test ## Everything CI runs, locally
