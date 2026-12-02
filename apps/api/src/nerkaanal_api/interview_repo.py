"""Interview rows: creation and lookup."""

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from nerkaanal_api.db import GuestSession, Interview
from nerkaanal_core.domain import InterviewMode, InterviewPlan, InterviewStatus, new_id

GUEST_TTL = timedelta(hours=24)


async def create_interview(
    session: AsyncSession, *, config: dict[str, Any], plan: InterviewPlan, now: datetime
) -> Interview:
    """shortcut: every interview gets its own anonymous guest session, until auth (T2.1, T2.2)."""
    guest = GuestSession(id=new_id(), ip_hash="", expires_at=now + GUEST_TTL)
    session.add(guest)
    await session.flush()
    interview = Interview(
        guest_session_id=guest.id,
        mode=InterviewMode.PRACTICE,
        config=config,
        plan=plan.model_dump(mode="json"),
        status=InterviewStatus.READY,
    )
    session.add(interview)
    await session.flush()
    await session.refresh(interview)
    return interview


async def find_interview(session: AsyncSession, interview_id: UUID) -> Interview | None:
    return await session.scalar(
        select(Interview).where(Interview.id == interview_id, Interview.deleted_at.is_(None))
    )
