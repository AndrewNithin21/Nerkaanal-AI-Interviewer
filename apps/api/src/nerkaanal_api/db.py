"""SQLAlchemy tables (docs/DATABASE_SCHEMA.md). Change them together with a migration."""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    MetaData,
    Numeric,
    UniqueConstraint,
    Uuid,
    false,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, CITEXT, JSONB, TEXT
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from nerkaanal_core.domain import (
    InterviewMode,
    InterviewStatus,
    LLMTask,
    RoleFamily,
    Speaker,
    Stage,
    TurnAction,
    UserRole,
    new_id,
)


def _enum(cls: type[StrEnum], name: str) -> Enum:
    return Enum(cls, name=name, values_callable=lambda e: [m.value for m in e])


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
    type_annotation_map = {  # noqa: RUF012 (SQLAlchemy reads it as a class attribute)
        str: TEXT,
        UUID: Uuid,
        datetime: DateTime(timezone=True),
        dict[str, Any]: JSONB,
        list[str]: ARRAY(TEXT),
        Decimal: Numeric(12, 6),
        UserRole: _enum(UserRole, "user_role"),
        RoleFamily: _enum(RoleFamily, "role_family"),
        InterviewMode: _enum(InterviewMode, "interview_mode"),
        InterviewStatus: _enum(InterviewStatus, "interview_status"),
        Stage: _enum(Stage, "stage"),
        Speaker: _enum(Speaker, "speaker"),
        TurnAction: _enum(TurnAction, "turn_action"),
        LLMTask: _enum(LLMTask, "llm_task"),
    }


class _Row(Base):
    __abstract__ = True

    id: Mapped[UUID] = mapped_column(primary_key=True, default=new_id)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class User(_Row):
    __tablename__ = "users"

    clerk_user_id: Mapped[str] = mapped_column(unique=True)
    email: Mapped[str] = mapped_column(CITEXT, unique=True)
    display_name: Mapped[str | None]
    role: Mapped[UserRole] = mapped_column(server_default=UserRole.CANDIDATE.value)
    target_role_family: Mapped[RoleFamily | None]
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())
    deleted_at: Mapped[datetime | None]


class GuestSession(_Row):
    __tablename__ = "guest_sessions"

    ip_hash: Mapped[str]
    expires_at: Mapped[datetime]
    claimed_by_user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))


class Interview(_Row):
    __tablename__ = "interviews"
    __table_args__ = (
        CheckConstraint("num_nonnulls(owner_user_id, guest_session_id) = 1", name="one_owner"),
        Index("ix_interviews_owner_user_id_created_at", "owner_user_id", text("created_at DESC")),
        Index(
            "ix_interviews_status",
            "status",
            postgresql_where=text("status IN ('live', 'evaluating')"),
        ),
    )

    owner_user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    guest_session_id: Mapped[UUID | None] = mapped_column(ForeignKey("guest_sessions.id"))
    mode: Mapped[InterviewMode]
    preset: Mapped[str | None]
    config: Mapped[dict[str, Any]]
    plan: Mapped[dict[str, Any] | None]
    status: Mapped[InterviewStatus] = mapped_column(server_default=InterviewStatus.DRAFT.value)
    current_stage: Mapped[Stage | None]
    # Grows with every turn and only the store reads it, so plain lookups skip it.
    state_snapshot: Mapped[dict[str, Any] | None] = mapped_column(deferred=True)
    consent: Mapped[dict[str, Any] | None]
    livekit_room: Mapped[str | None] = mapped_column(unique=True)
    recording_key: Mapped[str | None]
    trace_id: Mapped[str | None]
    started_at: Mapped[datetime | None]
    ended_at: Mapped[datetime | None]
    end_reason: Mapped[str | None]
    cost_usd: Mapped[Decimal] = mapped_column(server_default="0")
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())
    deleted_at: Mapped[datetime | None]


class TurnRow(_Row):
    __tablename__ = "turns"
    __table_args__ = (
        UniqueConstraint("interview_id", "seq"),  # its index also serves lookups by interview
        Index("ix_turns_competency_tags", "competency_tags", postgresql_using="gin"),
    )

    interview_id: Mapped[UUID] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"))
    seq: Mapped[int]
    speaker: Mapped[Speaker]
    stage: Mapped[Stage]
    action: Mapped[TurnAction | None]
    text: Mapped[str]
    start_offset_ms: Mapped[int]
    end_offset_ms: Mapped[int]
    interrupted: Mapped[bool] = mapped_column(server_default=false())
    question_id: Mapped[UUID | None]
    competency_tags: Mapped[list[str] | None]
    analysis: Mapped[dict[str, Any] | None]


class LLMCallRow(_Row):
    __tablename__ = "llm_calls"
    __table_args__ = (
        Index("ix_llm_calls_interview_id", "interview_id"),
        Index("ix_llm_calls_created_at", "created_at", postgresql_using="brin"),
        Index("ix_llm_calls_created_at_task", "created_at", "task"),
    )

    # Cost history outlives the interview (DATABASE_SCHEMA §5)
    interview_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("interviews.id", ondelete="SET NULL")
    )
    task: Mapped[LLMTask]
    provider: Mapped[str]
    model: Mapped[str]
    prompt_name: Mapped[str]
    prompt_version: Mapped[str]
    input_tokens: Mapped[int]
    output_tokens: Mapped[int]
    cached_tokens: Mapped[int]
    cost_usd: Mapped[Decimal]
    latency_ms: Mapped[int]
    ttft_ms: Mapped[int | None]
    status: Mapped[str]
    error_code: Mapped[str | None]
    langfuse_trace_id: Mapped[str | None]


class LatencySample(_Row):
    __tablename__ = "latency_samples"
    __table_args__ = (Index("ix_latency_samples_interview_id", "interview_id"),)

    interview_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("interviews.id", ondelete="SET NULL")
    )
    turn_id: Mapped[UUID | None] = mapped_column(ForeignKey("turns.id", ondelete="SET NULL"))
    eot_ms: Mapped[int | None]
    stt_ms: Mapped[int | None]
    llm_ttft_ms: Mapped[int | None]
    tts_ttfa_ms: Mapped[int | None]
    total_ms: Mapped[int | None]
    model: Mapped[str | None]
    fallback_used: Mapped[bool] = mapped_column(server_default=false())
