"""Adds to the permanent history of a case, and tells the passenger about it."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError
from app.db.enums import EventType, MessageStatus, SenderType
from app.models import Case, CaseEvent, Message

# The passenger must hear about these. ``scripts/check_integrity.py`` looks for any without a
# message. When one click causes several events, one message is enough.
TOLD_TO_PASSENGER = (
    EventType.RESERVED,
    EventType.RESERVATION_CANCELLED,
    EventType.DELIVERED,
    EventType.CLOSED,
)


async def record_event(
    session: AsyncSession, case: Case, event: CaseEvent, *, tell_passenger: str | None
) -> None:
    """Save an event of a case and the chat message that announces it. Lock the case first.

    The reason of an event is for staff only, so never put it into ``tell_passenger``.
    """
    event.case_id = case.id
    session.add(event)
    await session.flush()
    if tell_passenger is not None:
        session.add(
            Message(
                case_id=case.id,
                seq=case.next_message_seq(),
                sender_type=SenderType.SYSTEM,
                content=tell_passenger,
                status=MessageStatus.COMPLETE,
                event_id=event.id,
            )
        )
        await session.flush()


async def find_event(
    session: AsyncSession, actor_id: uuid.UUID, action_id: uuid.UUID, event_type: EventType
) -> CaseEvent | None:
    event: CaseEvent | None = await session.scalar(
        select(CaseEvent).where(
            CaseEvent.actor_id == actor_id,
            CaseEvent.client_action_id == action_id,
            CaseEvent.event_type == event_type,
        )
    )
    return event


def require_same_request(is_same: bool) -> None:
    if not is_same:
        raise ConflictError("duplicate_request", "This ID was already used for another request.")
