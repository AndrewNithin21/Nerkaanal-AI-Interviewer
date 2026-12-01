# ADR-0008: Monorepo with uv and pnpm workspaces

- **Status:** Accepted
- **Date:** 2026-12-01

## Context
Three deployables (web, API/worker, agent) share Python domain logic (`packages/core`) and API contracts. Reviewers should be able to see the whole system in one repository.

## Decision
A single monorepo:
- **uv workspace** for Python (`packages/core`, `apps/api`, `apps/agent`, `evals`).
- **pnpm workspace** for TypeScript (`apps/web`, optional `packages/ui`).
- A root `Makefile` provides unified commands (`make dev`, `make test`, `make lint`, `make evals`).
- The TypeScript API client is generated from FastAPI's OpenAPI schema (`make gen-client`). CI fails if the generated client is stale.

## Alternatives considered
- **Polyrepo:** contract drift and harder reviews.
- **Nx / Turborepo for everything:** weak Python support; unnecessary complexity at this size.

## Consequences
- Atomic cross-cutting changes in a single PR, and shared CI.
- CI uses path filters so web-only changes don't run the Python evals.
