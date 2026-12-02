"""The per-turn LangGraph: guard → route → one node per action (ADR-0004).

Nodes only update the interview state. The single streaming LLM call happens afterwards,
in the engine, so tokens reach the transport without passing through the graph.
"""

from datetime import datetime
from functools import lru_cache
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from nerkaanal_core.domain import GuardrailFlag, GuardrailKind, InterviewState, TurnAction
from nerkaanal_core.guardrails import is_injection_attempt
from nerkaanal_core.interview_graph.router import Decision, decide


class TurnContext(TypedDict, total=False):
    state: InterviewState
    candidate_text: str
    now: datetime
    decision: Decision


def _guard(ctx: TurnContext) -> TurnContext:
    state = ctx["state"]
    if is_injection_attempt(ctx["candidate_text"]):
        state.flags.append(GuardrailFlag(kind=GuardrailKind.INJECTION, seq=state.turns[-1].seq))
    return {}


def _route(ctx: TurnContext) -> TurnContext:
    return {"decision": decide(ctx["state"], ctx["candidate_text"], ctx["now"])}


def _ask(ctx: TurnContext) -> TurnContext:
    state, question = ctx["state"], ctx["decision"].question
    state.pending_probe = None
    state.probes_on_question = 0
    if question:
        state.asked_question_ids.append(question.id)
    return {}


def _transition(ctx: TurnContext) -> TurnContext:
    ctx["state"].stage = ctx["decision"].stage
    ctx["state"].stage_started_at = ctx["now"]
    return _ask(ctx)


def _probe(ctx: TurnContext) -> TurnContext:
    ctx["state"].pending_probe = None
    ctx["state"].probes_on_question += 1
    return {}


def _hint(ctx: TurnContext) -> TurnContext:
    ctx["state"].hints_given += 1
    return {}


def _close(ctx: TurnContext) -> TurnContext:
    ctx["state"].end_reason = ctx["decision"].end_reason
    return {}


def _say_only(_: TurnContext) -> TurnContext:
    return {}


_ACTION_NODES = {
    TurnAction.ASK_NEW_QUESTION: _ask,
    TurnAction.FOLLOW_UP_PROBE: _probe,
    TurnAction.CLARIFY: _say_only,
    TurnAction.HINT: _hint,
    TurnAction.ACKNOWLEDGE_AND_TRANSITION: _transition,
    TurnAction.REDIRECT: _say_only,
    TurnAction.CLOSE: _close,
    TurnAction.ANSWER: _say_only,
}


@lru_cache
def turn_graph() -> Any:
    graph: Any = StateGraph(TurnContext)  # its node overloads reject plain TypedDict functions
    graph.add_node("guard", _guard)
    graph.add_node("route", _route)
    graph.add_edge(START, "guard")
    graph.add_edge("guard", "route")
    for action, node in _ACTION_NODES.items():
        graph.add_node(action.value, node)
        graph.add_edge(action.value, END)
    graph.add_conditional_edges(
        "route", lambda ctx: ctx["decision"].action.value, [a.value for a in _ACTION_NODES]
    )
    return graph.compile()


def plan_turn(state: InterviewState, candidate_text: str, now: datetime) -> Decision:
    """Decide the next action and apply it to `state`."""
    result = turn_graph().invoke({"state": state, "candidate_text": candidate_text, "now": now})
    decision: Decision = result["decision"]
    return decision
