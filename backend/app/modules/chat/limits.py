import uuid
from datetime import timedelta
from typing import ClassVar

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models import Case, Message, ModelRun, Trip

ANSWERS = 10
WINDOW = timedelta(minutes=1)


class TooManyAnswersError(AppError):
    status_code = 429
    headers: ClassVar[dict[str, str]] = {"Retry-After": str(int(WINDOW.total_seconds()))}

    def __init__(self) -> None:
        super().__init__("too_many_answers", "The assistant was asked too often. Try again later.")


async def check_answer_limit(session: AsyncSession, passenger_id: uuid.UUID) -> None:
    recent = await session.scalar(
        select(func.count())
        .select_from(ModelRun)
        .join(Message, Message.id == ModelRun.message_id)
        .join(Case, Case.id == Message.case_id)
        .join(Trip, Trip.id == Case.trip_id)
        .where(Trip.passenger_id == passenger_id, ModelRun.created_at > func.now() - WINDOW)
    )
    if recent is not None and recent >= ANSWERS:
        raise TooManyAnswersError
