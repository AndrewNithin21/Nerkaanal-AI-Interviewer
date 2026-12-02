"""The deterministic router: state + candidate text + time → the interviewer's next action."""

import re
from datetime import datetime

from pydantic import BaseModel

from nerkaanal_core.domain import (
    SIGNAL_RANK,
    EndReason,
    InterviewState,
    ProbeHint,
    SeedQuestion,
    SignalLevel,
    Stage,
    StagePlan,
    TurnAction,
)
from nerkaanal_core.guardrails import is_injection_attempt
from nerkaanal_core.interview_graph.timekeeper import (
    next_stage,
    only_wrap_up_left,
    stage_may_end,
    stage_time_up,
    total_time_up,
)

MAX_PROBES_PER_QUESTION = 2
MAX_HINT_LEVEL = 3
_SHORT_REQUEST_CHARS = 120  # longer texts are answers, whatever phrases they contain

_CLARIFY = re.compile(
    r"\b(?:(?:can|could|would) you (?:please )?(?:repeat|rephrase|clarify|say that again)"
    r"|what do you mean|(?:didn't|did not|don't|do not) (?:quite )?understand (?:the|your) question"
    r"|(?:repeat|rephrase) (?:the|your) question|come again)\b",
    re.IGNORECASE,
)
_NO_QUESTIONS = re.compile(
    r"^\s*(?:no|nope|nah|none|nothing)\b(?:[^?]*\b(?:good|fine|thanks?|thank you|questions?|else"
    r"|all|set)\b[^?]*|[\s.!,]*)$",
    re.IGNORECASE,
)


class Decision(BaseModel):
    action: TurnAction
    stage: Stage
    why: str
    question: SeedQuestion | None = None
    competency: str | None = None
    probe: ProbeHint | None = None
    hint_level: int = 0
    end_reason: EndReason | None = None


def decide(state: InterviewState, candidate_text: str, now: datetime) -> Decision:
    if total_time_up(state, now):
        return _close(state, EndReason.TIME_UP)
    if state.stage is Stage.WRAP_UP:
        return _close(state, EndReason.COMPLETED)

    following = next_stage(state, now)
    if stage_time_up(state, now):
        return _transition(state, following, "stage time used up")
    if only_wrap_up_left(state, now):
        return _transition(state, following, "only wrap-up time is left")

    text = candidate_text.strip()
    if is_injection_attempt(text):
        return Decision(action=TurnAction.REDIRECT, stage=state.stage, why="off track")
    if len(text) <= _SHORT_REQUEST_CHARS and _CLARIFY.search(text):
        return Decision(action=TurnAction.CLARIFY, stage=state.stage, why="asked to clarify")
    if state.stage is Stage.CODING and state.code_context and state.code_context.stuck:
        level = min(state.hints_given + 1, MAX_HINT_LEVEL)
        return Decision(
            action=TurnAction.HINT, stage=state.stage, hint_level=level, why="stuck on the code"
        )

    if state.stage is Stage.INTRO:
        return _transition(state, following, "introduction done")
    if state.stage is Stage.CANDIDATE_QUESTIONS:
        if _NO_QUESTIONS.match(text):
            return _transition(state, following, "no more questions")
        return Decision(action=TurnAction.ANSWER, stage=state.stage, why="candidate asked")
    if _covered(state) and stage_may_end(state, now):
        return _transition(state, following, "stage coverage met")

    if state.pending_probe and state.probes_on_question < MAX_PROBES_PER_QUESTION:
        return Decision(
            action=TurnAction.FOLLOW_UP_PROBE,
            stage=state.stage,
            probe=state.pending_probe,
            why=state.pending_probe.reason or "answer worth probing",
        )
    question, competency = _pick_question(state, state.stage_plan)
    return Decision(
        action=TurnAction.ASK_NEW_QUESTION,
        stage=state.stage,
        question=question,
        competency=competency,
        why=f"needs more signal on {competency}" if competency else "stage time left",
    )


def _close(state: InterviewState, reason: EndReason) -> Decision:
    return Decision(action=TurnAction.CLOSE, stage=state.stage, end_reason=reason, why=reason.value)


def _transition(state: InterviewState, to: StagePlan, why: str) -> Decision:
    question, competency = _pick_question(state, to)
    return Decision(
        action=TurnAction.ACKNOWLEDGE_AND_TRANSITION,
        stage=to.stage,
        question=question,
        competency=competency,
        why=why,
    )


def _covered(state: InterviewState) -> bool:
    competencies = state.stage_plan.competencies
    return bool(competencies) and all(
        state.coverage.get(c) is SignalLevel.SUFFICIENT for c in competencies
    )


def _pick_question(
    state: InterviewState, stage: StagePlan
) -> tuple[SeedQuestion | None, str | None]:
    """The unasked question on the least-covered competency, closest to current difficulty."""

    def coverage(competency: str) -> int:
        return SIGNAL_RANK[state.coverage.get(competency, SignalLevel.NONE)]

    by_need = sorted(stage.competencies, key=coverage)
    unasked = [q for q in stage.seed_questions if q.id not in state.asked_question_ids]
    for competency in by_need:
        matching = [q for q in unasked if q.competency == competency]
        if matching:
            return min(matching, key=lambda q: abs(q.difficulty - state.difficulty)), competency
    return None, by_need[0] if by_need else None
