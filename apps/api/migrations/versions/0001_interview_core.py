"""interview core

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

USER_ROLE = postgresql.ENUM("candidate", "recruiter", "admin", name="user_role", create_type=False)
ROLE_FAMILY = postgresql.ENUM(
    "ai_engineer",
    "data_engineer",
    "ml_engineer",
    "software_engineer",
    "other",
    name="role_family",
    create_type=False,
)
INTERVIEW_MODE = postgresql.ENUM(
    "demo", "practice", "invited", name="interview_mode", create_type=False
)
INTERVIEW_STATUS = postgresql.ENUM(
    "draft",
    "planning",
    "ready",
    "live",
    "interrupted",
    "completed",
    "evaluating",
    "evaluated",
    "failed",
    "abandoned",
    name="interview_status",
    create_type=False,
)
STAGE = postgresql.ENUM(
    "intro",
    "resume_deep_dive",
    "technical",
    "coding",
    "system_design",
    "behavioral",
    "candidate_questions",
    "wrap_up",
    name="stage",
    create_type=False,
)
LLM_TASK = postgresql.ENUM(
    "turn",
    "analyze",
    "plan",
    "parse_resume",
    "extract_matrix",
    "evaluate",
    "report",
    "vision",
    "guardrail",
    "embed",
    name="llm_task",
    create_type=False,
)
SPEAKER = postgresql.ENUM("interviewer", "candidate", "system", name="speaker", create_type=False)
TURN_ACTION = postgresql.ENUM(
    "ask_new_question",
    "follow_up_probe",
    "clarify",
    "hint",
    "acknowledge_and_transition",
    "redirect",
    "close",
    "answer",
    name="turn_action",
    create_type=False,
)
ENUMS = [
    USER_ROLE,
    ROLE_FAMILY,
    INTERVIEW_MODE,
    INTERVIEW_STATUS,
    STAGE,
    LLM_TASK,
    SPEAKER,
    TURN_ACTION,
]


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS citext")
    for enum in ENUMS:
        enum.create(op.get_bind())
    op.create_table(
        "users",
        sa.Column("clerk_user_id", sa.TEXT(), nullable=False),
        sa.Column("email", postgresql.CITEXT(), nullable=False),
        sa.Column("display_name", sa.TEXT(), nullable=True),
        sa.Column("role", USER_ROLE, server_default="candidate", nullable=False),
        sa.Column("target_role_family", ROLE_FAMILY, nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("clerk_user_id", name=op.f("uq_users_clerk_user_id")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )
    op.create_table(
        "guest_sessions",
        sa.Column("ip_hash", sa.TEXT(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("claimed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["claimed_by_user_id"],
            ["users.id"],
            name=op.f("fk_guest_sessions_claimed_by_user_id_users"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_guest_sessions")),
    )
    op.create_table(
        "interviews",
        sa.Column("owner_user_id", sa.Uuid(), nullable=True),
        sa.Column("guest_session_id", sa.Uuid(), nullable=True),
        sa.Column("mode", INTERVIEW_MODE, nullable=False),
        sa.Column("preset", sa.TEXT(), nullable=True),
        sa.Column("config", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("plan", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("status", INTERVIEW_STATUS, server_default="draft", nullable=False),
        sa.Column("current_stage", STAGE, nullable=True),
        sa.Column("state_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("consent", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("livekit_room", sa.TEXT(), nullable=True),
        sa.Column("recording_key", sa.TEXT(), nullable=True),
        sa.Column("trace_id", sa.TEXT(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_reason", sa.TEXT(), nullable=True),
        sa.Column(
            "cost_usd", sa.Numeric(precision=12, scale=6), server_default="0", nullable=False
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "num_nonnulls(owner_user_id, guest_session_id) = 1",
            name=op.f("ck_interviews_one_owner"),
        ),
        sa.ForeignKeyConstraint(
            ["guest_session_id"],
            ["guest_sessions.id"],
            name=op.f("fk_interviews_guest_session_id_guest_sessions"),
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"], ["users.id"], name=op.f("fk_interviews_owner_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interviews")),
        sa.UniqueConstraint("livekit_room", name=op.f("uq_interviews_livekit_room")),
    )
    op.create_index(
        "ix_interviews_owner_user_id_created_at",
        "interviews",
        ["owner_user_id", sa.literal_column("created_at DESC")],
        unique=False,
    )
    op.create_index(
        "ix_interviews_status",
        "interviews",
        ["status"],
        unique=False,
        postgresql_where=sa.text("status IN ('live', 'evaluating')"),
    )
    op.create_table(
        "llm_calls",
        sa.Column("interview_id", sa.Uuid(), nullable=True),
        sa.Column("task", LLM_TASK, nullable=False),
        sa.Column("provider", sa.TEXT(), nullable=False),
        sa.Column("model", sa.TEXT(), nullable=False),
        sa.Column("prompt_name", sa.TEXT(), nullable=False),
        sa.Column("prompt_version", sa.TEXT(), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=False),
        sa.Column("output_tokens", sa.Integer(), nullable=False),
        sa.Column("cached_tokens", sa.Integer(), nullable=False),
        sa.Column("cost_usd", sa.Numeric(precision=12, scale=6), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("ttft_ms", sa.Integer(), nullable=True),
        sa.Column("status", sa.TEXT(), nullable=False),
        sa.Column("error_code", sa.TEXT(), nullable=True),
        sa.Column("langfuse_trace_id", sa.TEXT(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["interview_id"],
            ["interviews.id"],
            name=op.f("fk_llm_calls_interview_id_interviews"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_llm_calls")),
    )
    op.create_index(
        "ix_llm_calls_created_at",
        "llm_calls",
        ["created_at"],
        unique=False,
        postgresql_using="brin",
    )
    op.create_index(
        "ix_llm_calls_created_at_task", "llm_calls", ["created_at", "task"], unique=False
    )
    op.create_index("ix_llm_calls_interview_id", "llm_calls", ["interview_id"], unique=False)
    op.create_table(
        "turns",
        sa.Column("interview_id", sa.Uuid(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("speaker", SPEAKER, nullable=False),
        sa.Column("stage", STAGE, nullable=False),
        sa.Column("action", TURN_ACTION, nullable=True),
        sa.Column("text", sa.TEXT(), nullable=False),
        sa.Column("start_offset_ms", sa.Integer(), nullable=False),
        sa.Column("end_offset_ms", sa.Integer(), nullable=False),
        sa.Column("interrupted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("question_id", sa.Uuid(), nullable=True),
        sa.Column("competency_tags", postgresql.ARRAY(sa.TEXT()), nullable=True),
        sa.Column("analysis", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["interview_id"],
            ["interviews.id"],
            name=op.f("fk_turns_interview_id_interviews"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_turns")),
        sa.UniqueConstraint("interview_id", "seq", name=op.f("uq_turns_interview_id_seq")),
    )
    op.create_index(
        "ix_turns_competency_tags",
        "turns",
        ["competency_tags"],
        unique=False,
        postgresql_using="gin",
    )
    op.create_table(
        "latency_samples",
        sa.Column("interview_id", sa.Uuid(), nullable=True),
        sa.Column("turn_id", sa.Uuid(), nullable=True),
        sa.Column("eot_ms", sa.Integer(), nullable=True),
        sa.Column("stt_ms", sa.Integer(), nullable=True),
        sa.Column("llm_ttft_ms", sa.Integer(), nullable=True),
        sa.Column("tts_ttfa_ms", sa.Integer(), nullable=True),
        sa.Column("total_ms", sa.Integer(), nullable=True),
        sa.Column("model", sa.TEXT(), nullable=True),
        sa.Column("fallback_used", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["interview_id"],
            ["interviews.id"],
            name=op.f("fk_latency_samples_interview_id_interviews"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["turn_id"],
            ["turns.id"],
            name=op.f("fk_latency_samples_turn_id_turns"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_latency_samples")),
    )
    op.create_index(
        "ix_latency_samples_interview_id", "latency_samples", ["interview_id"], unique=False
    )
    op.execute(
        """
        CREATE FUNCTION set_updated_at() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            NEW.updated_at = now();
            RETURN NEW;
        END
        $$
        """
    )
    for table in ("users", "interviews"):
        op.execute(
            f"CREATE TRIGGER set_updated_at BEFORE UPDATE ON {table} "
            "FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
        )


def downgrade() -> None:
    op.drop_table("latency_samples")
    op.drop_table("turns")
    op.drop_table("llm_calls")
    op.drop_table("interviews")
    op.drop_table("guest_sessions")
    op.drop_table("users")
    op.execute("DROP FUNCTION set_updated_at")
    for enum in ENUMS:
        enum.drop(op.get_bind())
