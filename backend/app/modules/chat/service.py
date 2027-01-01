"""The passenger's side of a case: reading the chat, writing in it, and asking for answers."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.core.errors import ConflictError, NotFoundError
from app.db.enums import CaseStatus, MessageStatus, RunEndReason, RunStatus, SenderType
from app.db.leases import RunOwner, end_run, start_run
from app.db.locks import lock_case, lock_model_run
from app.models import Case, Message, ModelRun, Trip
from app.modules.chat.limits import check_answer_limit
from app.modules.chat.model import ModelMessage
from app.modules.chat.prompt import build_prompt
from app.modules.chat.schemas import NewMessage

LIVE = (MessageStatus.STREAMING, MessageStatus.COMPLETE)


@dataclass(frozen=True)
class ReplyJob:
    """A reply that is saved and still empty. The worker needs this to write it."""

    case_id: uuid.UUID
    reply_id: uuid.UUID
    owner: RunOwner
    prompt: list[ModelMessage]


@dataclass(frozen=True)
class Sent:
    message: Message
    reply: Message | None
    job: ReplyJob | None


async def list_cases(
    session: AsyncSession,
    passenger_id: uuid.UUID,
    *,
    trip_id: uuid.UUID | None,
    limit: int,
    offset: int,
) -> Sequence[Case]:
    query = (
        select(Case)
        .join(Case.trip)
        .where(Trip.passenger_id == passenger_id)
        .options(joinedload(Case.assigned_operator))
        .order_by(Case.created_at.desc(), Case.id.desc())
        .limit(limit)
        .offset(offset)
    )
    if trip_id is not None:
        query = query.where(Case.trip_id == trip_id)
    async with session.begin():
        cases = await session.scalars(query)
        return cases.all()


async def get_chat(session: AsyncSession, case_id: uuid.UUID, passenger_id: uuid.UUID) -> Case:
    async with session.begin():
        return await _load_chat(session, case_id, passenger_id)


async def send_message(
    session: AsyncSession, case_id: uuid.UUID, passenger_id: uuid.UUID, new: NewMessage
) -> Sent:
    """Save the message, and an empty reply to it, before the model is asked.

    A repeated request gets the first result again and never reaches the model.
    """
    async with session.begin():
        case = await _lock_own_case(session, case_id, passenger_id)

        # First of all, so that a repeated request gets the same answer even if the case was
        # closed or accepted in the meantime.
        sent_before = await session.scalar(
            select(Message).where(
                Message.sender_id == passenger_id,
                Message.client_message_id == new.client_message_id,
            )
        )
        if sent_before is not None:
            if (sent_before.case_id, sent_before.content) != (case.id, new.content):
                raise ConflictError(
                    "duplicate_request", "This ID was already used for another message."
                )
            return Sent(sent_before, await _newest_reply(session, sent_before), None)

        if case.status is CaseStatus.CLOSED:
            raise _case_closed()
        message = Message(
            case_id=case.id,
            seq=case.next_message_seq(),
            sender_type=SenderType.PASSENGER,
            sender_id=passenger_id,
            client_message_id=new.client_message_id,
            content=new.content,
            status=MessageStatus.COMPLETE,
        )
        session.add(message)
        await session.flush()
        if case.status is not CaseStatus.ASSISTANT:
            return Sent(message, None, None)
        return await _start_reply(session, case, message, passenger_id)


async def request_reply(session: AsyncSession, case_id: uuid.UUID, passenger_id: uuid.UUID) -> Sent:
    """Answer the passenger's last message: for a new case, or again after a failed reply.

    The question is not saved again. If it already has a live reply, that one is returned.
    """
    async with session.begin():
        case = await _lock_own_case(session, case_id, passenger_id)
        if case.status is CaseStatus.CLOSED:
            raise _case_closed()
        if case.status is CaseStatus.IN_PROGRESS:
            raise ConflictError("operator_responsible", "An operator answers in this case now.")
        question = await session.scalar(
            select(Message)
            .where(Message.case_id == case.id, Message.sender_type == SenderType.PASSENGER)
            .order_by(Message.seq.desc())
            .limit(1)
        )
        if question is None:
            raise ConflictError("nothing_to_answer", "The passenger has not written anything yet.")
        reply = await _newest_reply(session, question)
        if reply is not None and reply.status in LIVE:
            return Sent(question, reply, None)
        if case.status is CaseStatus.WAITING:
            raise ConflictError("waiting_for_operator", "The passenger has asked for an operator.")
        return await _start_reply(session, case, question, passenger_id)


async def stop_reply(session: AsyncSession, case_id: uuid.UUID, passenger_id: uuid.UUID) -> Case:
    """End the reply that is being written and keep its text, marked as interrupted."""
    async with session.begin():
        case = await _lock_own_case(session, case_id, passenger_id)
        await _end_running_replies(session, case.id, RunEndReason.PASSENGER_STOPPED)
        await session.flush()
        return await _load_chat(session, case.id, passenger_id)


async def check_reply(
    session: AsyncSession, case_id: uuid.UUID, reply_id: uuid.UUID, passenger_id: uuid.UUID
) -> None:
    """Raise unless this is an assistant reply in a case of this passenger."""
    async with session.begin():
        found = await session.scalar(
            select(Message.id)
            .join(Message.case)
            .join(Case.trip)
            .where(
                Message.id == reply_id,
                Message.case_id == case_id,
                Message.sender_type == SenderType.ASSISTANT,
                Trip.passenger_id == passenger_id,
            )
        )
    if found is None:
        raise NotFoundError("reply_not_found", "There is no such reply.")


async def _start_reply(
    session: AsyncSession, case: Case, question: Message, passenger_id: uuid.UUID
) -> Sent:
    await check_answer_limit(session, passenger_id)
    await _end_running_replies(session, case.id, RunEndReason.REPLACED_BY_RETRY)
    chat = await session.scalars(
        select(Message).where(Message.case_id == case.id).order_by(Message.seq)
    )
    prompt = build_prompt(chat.all())
    reply = Message(
        case_id=case.id,
        seq=case.next_message_seq(),
        sender_type=SenderType.ASSISTANT,
        content="",
        status=MessageStatus.STREAMING,
        reply_to_id=question.id,
    )
    session.add(reply)
    await session.flush()
    owner = await start_run(session, message_id=reply.id)
    return Sent(question, reply, ReplyJob(case.id, reply.id, owner, prompt))


async def _end_running_replies(
    session: AsyncSession, case_id: uuid.UUID, reason: RunEndReason
) -> None:
    running = await session.scalars(
        select(ModelRun.id)
        .join(Message, Message.id == ModelRun.message_id)
        .where(Message.case_id == case_id, ModelRun.status == RunStatus.RUNNING)
        .order_by(ModelRun.id)
    )
    for run_id in running.all():
        await end_run(session, await lock_model_run(session, run_id), reason)
    await session.flush()


async def _newest_reply(session: AsyncSession, question: Message) -> Message | None:
    reply: Message | None = await session.scalar(
        select(Message)
        .where(Message.reply_to_id == question.id, Message.sender_type == SenderType.ASSISTANT)
        .order_by(Message.seq.desc())
        .limit(1)
    )
    return reply


async def _lock_own_case(
    session: AsyncSession, case_id: uuid.UUID, passenger_id: uuid.UUID
) -> Case:
    case = await lock_case(session, case_id)
    owner_id = await session.scalar(select(Trip.passenger_id).where(Trip.id == case.trip_id))
    if owner_id != passenger_id:
        raise _case_not_found(case_id)
    return case


async def _load_chat(session: AsyncSession, case_id: uuid.UUID, passenger_id: uuid.UUID) -> Case:
    case = await session.scalar(
        select(Case)
        .join(Case.trip)
        .where(Case.id == case_id, Trip.passenger_id == passenger_id)
        .options(joinedload(Case.assigned_operator), selectinload(Case.messages))
        .execution_options(populate_existing=True)
    )
    if case is None:
        raise _case_not_found(case_id)
    return case


def _case_not_found(case_id: uuid.UUID) -> NotFoundError:
    # The same answer for a case of somebody else, so that nobody learns that it exists.
    return NotFoundError("case_not_found", f"There is no such case: {case_id}")


def _case_closed() -> ConflictError:
    return ConflictError("case_closed", "The case is already closed.")
