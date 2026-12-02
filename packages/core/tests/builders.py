"""Shared builders for interview-engine tests."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from nerkaanal_core.domain import (
    InterviewPlan,
    InterviewState,
    SeedQuestion,
    Stage,
    StagePlan,
    new_id,
)

T0 = datetime(2026, 12, 2, 10, 0, tzinfo=UTC)

Q_RAG_EASY = SeedQuestion(id=UUID(int=1), competency="rag", text="What is RAG?", difficulty=0.2)
Q_RAG_HARD = SeedQuestion(id=UUID(int=2), competency="rag", text="Scale RAG?", difficulty=0.8)
Q_EVAL = SeedQuestion(id=UUID(int=3), competency="evals", text="Evaluate LLMs?", difficulty=0.5)
Q_TEAM = SeedQuestion(id=UUID(int=4), competency="teamwork", text="A conflict?", difficulty=0.5)

# 30 minutes: intro 2, technical 14, behavioral 8, questions 4, wrap-up 2.
PLAN = InterviewPlan(
    role_title="AI Engineer",
    stages=[
        StagePlan(stage=Stage.INTRO, minutes=2),
        StagePlan(
            stage=Stage.TECHNICAL,
            minutes=14,
            competencies=["rag", "evals"],
            seed_questions=[Q_RAG_EASY, Q_RAG_HARD, Q_EVAL],
        ),
        StagePlan(
            stage=Stage.BEHAVIORAL,
            minutes=8,
            competencies=["teamwork"],
            seed_questions=[Q_TEAM],
        ),
        StagePlan(stage=Stage.CANDIDATE_QUESTIONS, minutes=4),
        StagePlan(stage=Stage.WRAP_UP, minutes=2),
    ],
)


def minutes(n: float) -> timedelta:
    return timedelta(minutes=n)


def in_stage(
    stage: Stage, plan: InterviewPlan = PLAN, *, total_elapsed: float = 5
) -> InterviewState:
    """A state that has just entered `stage`, `total_elapsed` minutes into the interview at T0."""
    return InterviewState(
        interview_id=new_id(),
        plan=plan,
        stage=stage,
        started_at=T0 - minutes(total_elapsed),
        stage_started_at=T0,
    )
