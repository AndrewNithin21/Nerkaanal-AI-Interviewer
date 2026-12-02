"""Domain models and enums (docs/DATABASE_SCHEMA.md §3, docs/ARCHITECTURE.md §5.2)."""

from datetime import datetime
from enum import StrEnum
from itertools import pairwise
from typing import Self
from uuid import UUID

from pydantic import BaseModel, Field, model_validator
from uuid_utils.compat import uuid7


def new_id() -> UUID:
    """UUIDv7: time-ordered, generated in the app."""
    return uuid7()


class UserRole(StrEnum):
    CANDIDATE = "candidate"
    RECRUITER = "recruiter"
    ADMIN = "admin"


class RoleFamily(StrEnum):
    AI_ENGINEER = "ai_engineer"
    DATA_ENGINEER = "data_engineer"
    ML_ENGINEER = "ml_engineer"
    SOFTWARE_ENGINEER = "software_engineer"
    OTHER = "other"


class Seniority(StrEnum):
    INTERN = "intern"
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    STAFF = "staff"


class InterviewMode(StrEnum):
    DEMO = "demo"
    PRACTICE = "practice"
    INVITED = "invited"


class InterviewStatus(StrEnum):
    DRAFT = "draft"
    PLANNING = "planning"
    READY = "ready"
    LIVE = "live"
    INTERRUPTED = "interrupted"
    COMPLETED = "completed"
    EVALUATING = "evaluating"
    EVALUATED = "evaluated"
    FAILED = "failed"
    ABANDONED = "abandoned"


class Stage(StrEnum):
    INTRO = "intro"
    RESUME_DEEP_DIVE = "resume_deep_dive"
    TECHNICAL = "technical"
    CODING = "coding"
    SYSTEM_DESIGN = "system_design"
    BEHAVIORAL = "behavioral"
    CANDIDATE_QUESTIONS = "candidate_questions"
    WRAP_UP = "wrap_up"


class Speaker(StrEnum):
    INTERVIEWER = "interviewer"
    CANDIDATE = "candidate"
    SYSTEM = "system"


class TurnAction(StrEnum):
    ASK_NEW_QUESTION = "ask_new_question"
    FOLLOW_UP_PROBE = "follow_up_probe"
    CLARIFY = "clarify"
    HINT = "hint"
    ACKNOWLEDGE_AND_TRANSITION = "acknowledge_and_transition"
    REDIRECT = "redirect"
    CLOSE = "close"
    ANSWER = "answer"


class LLMTask(StrEnum):
    TURN = "turn"
    ANALYZE = "analyze"
    PLAN = "plan"
    PARSE_RESUME = "parse_resume"
    EXTRACT_MATRIX = "extract_matrix"
    EVALUATE = "evaluate"
    REPORT = "report"
    VISION = "vision"
    GUARDRAIL = "guardrail"
    EMBED = "embed"


class EndReason(StrEnum):
    COMPLETED = "completed"
    TIME_UP = "time_up"
    USER_ENDED = "user_ended"
    BUDGET = "budget"
    DISCONNECTED = "disconnected"
    ERROR = "error"


class SignalLevel(StrEnum):
    NONE = "none"
    WEAK = "weak"
    SUFFICIENT = "sufficient"


SIGNAL_RANK = {SignalLevel.NONE: 0, SignalLevel.WEAK: 1, SignalLevel.SUFFICIENT: 2}


class GuardrailKind(StrEnum):
    INJECTION = "injection"
    BANNED_TOPIC = "banned_topic"


class SeedQuestion(BaseModel):
    id: UUID
    competency: str
    text: str
    difficulty: float = Field(ge=0, le=1)


# The order stages may appear in. Coding and system design share a rank: a plan has at most one.
_STAGE_RANK = {
    Stage.INTRO: 0,
    Stage.RESUME_DEEP_DIVE: 1,
    Stage.TECHNICAL: 2,
    Stage.CODING: 3,
    Stage.SYSTEM_DESIGN: 3,
    Stage.BEHAVIORAL: 4,
    Stage.CANDIDATE_QUESTIONS: 5,
    Stage.WRAP_UP: 6,
}


class StagePlan(BaseModel):
    stage: Stage
    minutes: float = Field(gt=0)
    competencies: list[str] = []
    seed_questions: list[SeedQuestion] = []


class InterviewPlan(BaseModel):
    schema_version: int = 1
    plan_version: int = 1
    role_title: str
    stages: list[StagePlan] = Field(min_length=2)

    @model_validator(mode="after")
    def _stages_in_order(self) -> Self:
        ranks = [_STAGE_RANK[s.stage] for s in self.stages]
        if any(a >= b for a, b in pairwise(ranks)):
            raise ValueError("stages must follow the interview state machine order")
        if self.stages[0].stage is not Stage.INTRO or self.stages[-1].stage is not Stage.WRAP_UP:
            raise ValueError("a plan starts with intro and ends with wrap_up")
        return self

    @property
    def total_minutes(self) -> float:
        return sum(s.minutes for s in self.stages)


class Turn(BaseModel):
    id: UUID = Field(default_factory=new_id)
    seq: int
    speaker: Speaker
    stage: Stage
    text: str
    action: TurnAction | None = None
    question_id: UUID | None = None
    interrupted: bool = False
    start_offset_ms: int
    end_offset_ms: int


class ProbeHint(BaseModel):
    text: str
    reason: str = ""


class CompetencySignal(BaseModel):
    competency: str
    level: SignalLevel


class TurnAnalysis(BaseModel):
    """Turn-analyzer output for one candidate turn (stored in `turns.analysis`)."""

    schema_version: int = 1
    signals: list[str] = []
    coverage: list[CompetencySignal] = []  # a list, as structured output can't express a map
    probe: ProbeHint | None = None
    difficulty_delta: float = Field(default=0, ge=-0.2, le=0.2)


class CodeContext(BaseModel):
    summary: str = ""
    stuck: bool = False


class GuardrailFlag(BaseModel):
    kind: GuardrailKind
    seq: int


class InterviewState(BaseModel):
    """Everything needed to resume an interview. Checkpointed after every turn."""

    schema_version: int = 1
    version: int = 0  # optimistic-concurrency counter, bumped by every checkpoint
    interview_id: UUID
    plan: InterviewPlan
    stage: Stage
    started_at: datetime
    stage_started_at: datetime
    turns: list[Turn] = []
    coverage: dict[str, SignalLevel] = {}
    difficulty: float = 0.5
    asked_question_ids: list[UUID] = []
    pending_probe: ProbeHint | None = None
    probes_on_question: int = 0
    analyzed_seqs: list[int] = []  # candidate turns whose analysis has been applied
    hints_given: int = 0
    code_context: CodeContext | None = None
    flags: list[GuardrailFlag] = []
    reply_pending_until: datetime | None = None
    end_reason: EndReason | None = None

    @property
    def stage_plan(self) -> StagePlan:
        return next(s for s in self.plan.stages if s.stage is self.stage)

    @property
    def next_seq(self) -> int:
        return len(self.turns) + 1


class PromptRef(BaseModel):
    name: str
    version: int


class LLMMessage(BaseModel):
    role: str
    content: str
    cacheable: bool = False


class LLMCall(BaseModel):
    """One provider attempt, as metered into `llm_calls`."""

    id: UUID = Field(default_factory=new_id)
    interview_id: UUID | None
    task: LLMTask
    provider: str
    model: str
    prompt_name: str
    prompt_version: str
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    cost_usd: float = 0
    latency_ms: int
    ttft_ms: int | None = None
    status: str
    error_code: str | None = None
    langfuse_trace_id: str | None = None
