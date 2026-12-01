# ADR-0004: LangGraph state machine with an off-critical-path turn analyzer

- **Status:** Accepted
- **Date:** 2026-12-01

## Context
Interviews need structure (stages, time budgets, coverage goals) and adaptivity (probes, difficulty). A single free-form prompt drifts, forgets time, and can't be tested. Running "analyze → decide → reply" as sequential LLM calls breaks the voice latency budget.

## Decision
- Model the interview as an explicit **LangGraph** state machine in `packages/core/interview_graph`.
- A **deterministic router** picks the next action from the state.
- Each turn makes **one streaming LLM call** on the critical path.
- A **turn analyzer** runs asynchronously, while the AI speaks, to update coverage, difficulty and the next probe for the *following* turn.
- State is checkpointed per turn (Redis hot, Postgres durable).

## Alternatives considered
- **Single mega-prompt:** untestable, unreliable time management.
- **Sequential analyze-then-reply:** +600–1200 ms per turn.
- **Hand-rolled state machine:** viable, but LangGraph gives checkpointing, graph visualization (Brain panel) and familiarity for reviewers.

## Consequences
- Stage transitions can be unit-tested deterministically with fake LLMs.
- Adaptation lags one turn behind. This is acceptable and invisible in practice, since human interviewers do the same.
- Dependence on LangGraph's API stability. Mitigated by keeping node logic in plain functions.
