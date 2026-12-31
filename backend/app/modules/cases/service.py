"""Create a case and save the passenger's description as its opening message."""

import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.db.enums import MessageStatus, SenderType
from app.db.rules import broken_rule
from app.models import Case, Message, Trip
from app.modules.cases.schemas import NewCase

OPENING_MESSAGE_SEQ = 1


async def create_case(session: AsyncSession, passenger_id: uuid.UUID, report: NewCase) -> Case:
    async with session.begin():
        trip_id = await session.scalar(
            select(Trip.id).where(Trip.id == report.trip_id, Trip.passenger_id == passenger_id)
        )
        if trip_id is None:
            raise NotFoundError("trip_not_found", "There is no such trip.")

        case = Case(
            trip_id=trip_id, item_type=report.item_type, last_message_seq=OPENING_MESSAGE_SEQ
        )
        message = Message(
            case=case,
            seq=OPENING_MESSAGE_SEQ,
            sender_type=SenderType.PASSENGER,
            sender_id=passenger_id,
            client_message_id=report.client_message_id or uuid.uuid4(),
            content=report.summary,
            status=MessageStatus.COMPLETE,
        )
        try:
            async with session.begin_nested():
                session.add(message)
                await session.flush()
        except IntegrityError as error:
            if broken_rule(error) != "uq_messages_client_id":
                raise
            # The savepoint removed the attempted case. Return the original on an exact retry.
            previous = await session.scalar(
                select(Case)
                .join(Message, Message.case_id == Case.id)
                .where(
                    Case.trip_id == trip_id,
                    Case.item_type == report.item_type,
                    Message.sender_id == passenger_id,
                    Message.client_message_id == report.client_message_id,
                    Message.seq == OPENING_MESSAGE_SEQ,
                    Message.content == report.summary,
                )
            )
            if previous is None:
                raise
            return previous
        return case
