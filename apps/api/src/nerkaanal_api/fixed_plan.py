"""shortcut: one fixed AI Engineer plan until the planner and question bank exist (T2.4, T2.8)."""

from uuid import UUID

from nerkaanal_core.domain import InterviewPlan, SeedQuestion, Stage, StagePlan

_TECHNICAL = [
    ("rag_systems", 0.3, "How would you explain retrieval-augmented generation to a colleague?"),
    ("rag_systems", 0.6, "How do you choose a chunking strategy for a RAG system?"),
    ("rag_systems", 0.8, "Retrieval recall is good but answers are still wrong. What do you do?"),
    ("llm_evaluation", 0.4, "How would you tell whether a prompt change made things better?"),
    ("llm_evaluation", 0.7, "What can go wrong when an LLM grades another LLM's output?"),
    ("llm_systems", 0.5, "How would you keep latency and cost down in an LLM feature?"),
    ("llm_systems", 0.8, "How would you protect an LLM agent that reads untrusted documents?"),
]
_BEHAVIORAL = [
    ("collaboration", 0.5, "Tell me about a time you disagreed with a technical decision."),
    ("ownership", 0.5, "Tell me about something you shipped that did not go as planned."),
]


def _questions(rows: list[tuple[str, float, str]], first_id: int) -> list[SeedQuestion]:
    return [
        SeedQuestion(id=UUID(int=first_id + i), competency=c, difficulty=d, text=t)
        for i, (c, d, t) in enumerate(rows)
    ]


def _stage(stage: Stage, minutes: float, questions: list[SeedQuestion]) -> StagePlan:
    competencies = list(dict.fromkeys(q.competency for q in questions))
    return StagePlan(
        stage=stage, minutes=minutes, competencies=competencies, seed_questions=questions
    )


def fixed_plan(duration_min: int) -> InterviewPlan:
    return InterviewPlan(
        role_title="AI Engineer",
        stages=[
            _stage(Stage.INTRO, duration_min * 0.1, []),
            _stage(Stage.TECHNICAL, duration_min * 0.5, _questions(_TECHNICAL, 1)),
            _stage(Stage.BEHAVIORAL, duration_min * 0.2, _questions(_BEHAVIORAL, 101)),
            _stage(Stage.CANDIDATE_QUESTIONS, duration_min * 0.1, []),
            _stage(Stage.WRAP_UP, duration_min * 0.1, []),
        ],
    )
