# ADR-0005: Postgres + pgvector as the single datastore

- **Status:** Accepted
- **Date:** 2026-12-01

## Context
We need relational data (users, interviews, turns, scores) and vector search over a modest corpus (thousands of questions, plus JD and résumé chunks). The hosting budget is free tier.

## Decision
Use **PostgreSQL with pgvector** (HNSW index) for both relational data and embeddings. Neon in production, Docker locally.

## Alternatives considered
- **Pinecone / Qdrant / Weaviate:** an extra service, a sync problem and another free-tier dependency, for a corpus small enough that pgvector handles it easily.
- **MongoDB:** weaker relational integrity for the core entities.

## Consequences
- One backup, one migration system (Alembic), transactional consistency between metadata and vectors, and SQL filtering combined with similarity search.
- At very large scale, a dedicated vector store might be needed. The `ports.VectorStore` interface keeps that swap contained.
