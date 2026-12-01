# ADR-0001: Record architecture decisions

- **Status:** Accepted
- **Date:** 2026-12-01

## Context
Nerkaanal AI makes many non-obvious trade-offs (voice stack, agent design, data stores). Future contributors and reviewers need to know *why* each choice was made, not only *what* was chosen.

## Decision
We record significant decisions as Architecture Decision Records in `docs/adr/`, using a lightweight MADR format:
- Context
- Decision
- Alternatives considered
- Consequences

ADRs are immutable once accepted. A changed decision gets a new ADR that supersedes the old one.

## Consequences
- Decisions are reviewable in PRs and discoverable from [ARCHITECTURE.md](../ARCHITECTURE.md).
- Writing an ADR adds a small overhead per decision, which is acceptable.
