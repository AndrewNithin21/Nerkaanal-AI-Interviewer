"""Stage and total time budgets (AC-FR-AGENT-04.1). Pure functions of state and time."""

from datetime import datetime

from nerkaanal_core.domain import InterviewPlan, InterviewState, StagePlan

# A covered stage may end early, but not before this share of its planned time.
MIN_STAGE_SHARE = 0.8


def total_minutes_left(plan: InterviewPlan, started_at: datetime, now: datetime) -> float:
    return plan.total_minutes - (now - started_at).total_seconds() / 60


def stage_minutes_used(state: InterviewState, now: datetime) -> float:
    return (now - state.stage_started_at).total_seconds() / 60


def total_time_up(state: InterviewState, now: datetime) -> bool:
    return total_minutes_left(state.plan, state.started_at, now) <= 0


def stage_time_up(state: InterviewState, now: datetime) -> bool:
    return stage_minutes_used(state, now) >= state.stage_plan.minutes


def stage_may_end(state: InterviewState, now: datetime) -> bool:
    return stage_minutes_used(state, now) >= state.stage_plan.minutes * MIN_STAGE_SHARE


def only_wrap_up_left(state: InterviewState, now: datetime) -> bool:
    return total_minutes_left(state.plan, state.started_at, now) <= state.plan.stages[-1].minutes


def next_stage(state: InterviewState, now: datetime) -> StagePlan:
    """The following planned stage, or wrap-up directly if only its time is left."""
    stages = state.plan.stages
    if only_wrap_up_left(state, now):
        return stages[-1]
    return stages[stages.index(state.stage_plan) + 1]
