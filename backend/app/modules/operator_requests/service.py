import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.db.enums import CaseStatus, EventType
from app.db.history import record_event
from app.db.locks import lock_case
from app.models import Case, CaseEvent, Trip


async def request_operator(
    session: AsyncSession, case_id: uuid.UUID, passenger_id: uuid.UUID, action_id: uuid.UUID
) -> Case:
    async with session.begin():
        case = await lock_case(session, case_id)
        owner = await session.scalar(select(Trip.passenger_id).where(Trip.id == case.trip_id))
        if owner != passenger_id:
            raise NotFoundError("case_not_found", f"There is no such case: {case_id}")
        if case.status is CaseStatus.CLOSED:
            raise ConflictError("case_closed", "The case is already closed.")
        if case.status is not CaseStatus.ASSISTANT:
            return case

        case.status = CaseStatus.WAITING
        event = CaseEvent(
            event_type=EventType.OPERATOR_REQUESTED,
            actor_id=passenger_id,
            client_action_id=action_id,
        )
        await record_event(session, case, event, tell_passenger=None)
        return case
