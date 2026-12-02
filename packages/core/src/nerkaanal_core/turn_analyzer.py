"""Reads one candidate answer off the critical path, to steer the next turn (ADR-0004)."""

from collections.abc import Sequence
from uuid import UUID

from nerkaanal_core.domain import (
    SIGNAL_RANK,
    InterviewState,
    LLMMessage,
    LLMTask,
    SignalLevel,
    Speaker,
    Turn,
    TurnAnalysis,
)
from nerkaanal_core.guardrails import delimit_candidate_input
from nerkaanal_core.ports import LLM
from nerkaanal_core.prompts import PromptRegistry


async def analyze_turn(
    llm: LLM,
    prompts: PromptRegistry,
    interview_id: UUID,
    competencies: Sequence[str],
    question: str,
    answer: Turn,
) -> TurnAnalysis:
    prompt = prompts.render(
        "analyze_turn",
        competencies=competencies,
        question=question,
        answer=delimit_candidate_input(answer.text),
    )
    return await llm.structured(
        LLMTask.ANALYZE,
        [LLMMessage(role="user", content=prompt.text)],
        TurnAnalysis,
        interview_id=interview_id,
        prompt_ref=prompt.ref,
    )


def apply_analysis(state: InterviewState, seq: int, analysis: TurnAnalysis) -> None:
    """Merge one analysis into the state. Coverage only ever rises."""
    planned = {c for s in state.plan.stages for c in s.competencies}
    for signal in analysis.coverage:
        current = state.coverage.get(signal.competency, SignalLevel.NONE)
        if signal.competency in planned and SIGNAL_RANK[signal.level] > SIGNAL_RANK[current]:
            state.coverage[signal.competency] = signal.level
    state.difficulty = min(1.0, max(0.0, state.difficulty + analysis.difficulty_delta))
    latest = max(t.seq for t in state.turns if t.speaker is Speaker.CANDIDATE)
    # A probe about an older answer or an earlier stage is stale.
    if seq == latest and state.turns[seq - 1].stage is state.stage:
        state.pending_probe = analysis.probe
    state.analyzed_seqs.append(seq)
