# ADR-0003: Separate interviewer and evaluator agents

- **Status:** Accepted
- **Date:** 2026-12-01

## Context
If the conversational agent also produces the final scores:
- Its judgment is contaminated by its own conversational framing ("I encouraged them, so they did well").
- It is exposed to candidate prompt injection.
- It scores under a latency constraint.

Scores must be explainable and evidence-linked (FR-EVAL-01/02).

## Decision
- The **interviewer** only conducts the interview. It tracks coverage signals to steer questions, and never produces final scores.
- A separate **evaluator** pipeline runs asynchronously after the interview. Its input is the redacted transcript, code artifacts, the rubric and the competency matrix only.
- The evaluator scores each competency independently, with mandatory evidence citations checked by a deterministic validator.

## Alternatives considered
- **Single agent scoring live:** cheaper, but biased, injectable and unexplainable.
- **Scoring every turn live:** adds latency and cost, and produces noisy per-turn scores.

## Consequences
- Higher-quality, auditable scores. Scores can be re-run with a new rubric or model version, which the eval suite does.
- The report arrives 30–60 s after the interview ends, not instantly. The UX covers this with a progress step list.
- Two prompt families have to be maintained and evaluated.
