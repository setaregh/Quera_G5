import uuid
from datetime import timedelta
from typing import ClassVar

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models import Summary

SUMMARIES = 5
WINDOW = timedelta(minutes=1)


class TooManySummariesError(AppError):
    status_code = 429
    headers: ClassVar[dict[str, str]] = {"Retry-After": str(int(WINDOW.total_seconds()))}

    def __init__(self) -> None:
        super().__init__("too_many_summaries", "Too many summaries of this case. Try again later.")


async def check_summary_limit(session: AsyncSession, case_id: uuid.UUID) -> None:
    recent = await session.scalar(
        select(func.count())
        .select_from(Summary)
        .where(Summary.case_id == case_id, Summary.created_at > func.now() - WINDOW)
    )
    if recent is not None and recent >= SUMMARIES:
        raise TooManySummariesError
