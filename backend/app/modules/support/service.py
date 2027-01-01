import uuid
from collections.abc import Sequence

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload
from sqlalchemy.orm.interfaces import ORMOption

from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.db.enums import (
    CaseStatus,
    CloseOutcome,
    EventType,
    ItemType,
    MessageStatus,
    ReservationStatus,
    RunEndReason,
    RunStatus,
    SenderType,
    UserRole,
)
from app.db.history import record_event
from app.db.leases import end_run
from app.db.locks import lock_case, lock_items, lock_model_run, lock_reservation
from app.models import Case, CaseEvent, InternalNote, Message, ModelRun, Reservation, Trip, User
from app.modules.support.schemas import (
    AcceptCase,
    CaseList,
    CloseCase,
    HandOffCase,
    NewNote,
    NewReply,
)

ACCEPTED_MESSAGE = "کارشناس پروندۀ شما را پذیرفت."
CANCELLED_MESSAGE = "رزرو وسیله برای پروندۀ شما لغو شد."
CLOSED_MESSAGE = "پروندۀ شما بدون تحویل وسیله بسته شد."

_SUMMARY: tuple[ORMOption, ...] = (
    joinedload(Case.assigned_operator),
    joinedload(Case.trip).options(joinedload(Trip.passenger), joinedload(Trip.vehicle)),
)
_DETAIL: tuple[ORMOption, ...] = (
    *_SUMMARY,
    selectinload(Case.messages).joinedload(Message.sender),
    selectinload(Case.notes).joinedload(InternalNote.author),
    selectinload(Case.events).options(
        joinedload(CaseEvent.actor), joinedload(CaseEvent.to_operator)
    ),
)


async def list_operators(session: AsyncSession) -> Sequence[User]:
    async with session.begin():
        operators = await session.scalars(
            select(User)
            .where(User.role == UserRole.OPERATOR, User.is_active)
            .order_by(User.full_name, User.id)
        )
        return operators.all()


async def list_cases(
    session: AsyncSession,
    operator_id: uuid.UUID,
    *,
    case_list: CaseList | None,
    tracking_code: str | None,
    item_type: ItemType | None,
    limit: int,
    offset: int,
) -> tuple[Sequence[Case], int]:
    query = _in_list(select(Case), case_list, operator_id)
    if tracking_code is not None:
        query = query.where(Case.tracking_code == _full_code(tracking_code))
    if item_type is not None:
        query = query.where(Case.item_type == item_type)
    async with session.begin():
        cases = await session.scalars(query.options(*_SUMMARY).limit(limit).offset(offset))
        matching = query.with_only_columns(Case.id).order_by(None).subquery()
        total = await session.scalar(select(func.count()).select_from(matching))
        return cases.all(), total or 0


async def get_case(session: AsyncSession, case_id: uuid.UUID) -> Case:
    async with session.begin():
        return await _load_detail(session, case_id)


async def accept_case(
    session: AsyncSession, case_id: uuid.UUID, operator_id: uuid.UUID, action: AcceptCase
) -> Case:
    async with session.begin():
        case = await lock_case(session, case_id)
        done = await _find_event(session, operator_id, action.client_action_id, EventType.ACCEPTED)
        if done is not None:
            _require_same_request(done.case_id == case.id)
            return await _load_detail(session, case.id)

        if case.status is CaseStatus.IN_PROGRESS:
            raise ConflictError("case_already_accepted", "An operator already accepted the case.")
        if case.status is CaseStatus.CLOSED:
            raise _case_closed()
        if case.status is not CaseStatus.WAITING:
            raise ConflictError("case_not_waiting", "The passenger has not asked for an operator.")

        case.status = CaseStatus.IN_PROGRESS
        case.assigned_operator_id = operator_id
        event = CaseEvent(
            event_type=EventType.ACCEPTED,
            actor_id=operator_id,
            client_action_id=action.client_action_id,
        )
        await record_event(session, case, event, tell_passenger=ACCEPTED_MESSAGE)
        await _stop_assistant(session, case.id)
        await session.flush()
        return await _load_detail(session, case.id)


async def hand_off_case(
    session: AsyncSession, case_id: uuid.UUID, operator_id: uuid.UUID, action: HandOffCase
) -> Case:
    async with session.begin():
        case = await lock_case(session, case_id)
        done = await _find_event(
            session, operator_id, action.client_action_id, EventType.HANDED_OFF
        )
        if done is not None:
            _require_same_request(
                done.case_id == case.id and done.to_operator_id == action.to_operator_id
            )
            return await _load_detail(session, case.id)

        _require_responsible(case, operator_id)
        if action.to_operator_id == operator_id:
            raise ConflictError("already_responsible", "The operator already has this case.")
        colleague = await session.scalar(
            select(User.id).where(
                User.id == action.to_operator_id, User.role == UserRole.OPERATOR, User.is_active
            )
        )
        if colleague is None:
            raise NotFoundError("operator_not_found", "There is no such active operator.")

        case.assigned_operator_id = colleague
        event = CaseEvent(
            event_type=EventType.HANDED_OFF,
            actor_id=operator_id,
            client_action_id=action.client_action_id,
            to_operator_id=colleague,
        )
        await record_event(session, case, event, tell_passenger=None)
        return await _load_detail(session, case.id)


async def close_case(
    session: AsyncSession, case_id: uuid.UUID, operator_id: uuid.UUID, action: CloseCase
) -> Case:
    async with session.begin():
        case = await lock_case(session, case_id)
        done = await _find_event(session, operator_id, action.client_action_id, EventType.CLOSED)
        if done is not None:
            _require_same_request(done.case_id == case.id and done.reason == action.reason)
            return await _load_detail(session, case.id)

        _require_responsible(case, operator_id)
        await _cancel_reservations(session, case, operator_id, action)
        case.status = CaseStatus.CLOSED
        case.close_outcome = CloseOutcome.NOT_DELIVERED
        case.close_reason = action.reason
        case.closed_at = func.clock_timestamp()
        event = CaseEvent(
            event_type=EventType.CLOSED,
            actor_id=operator_id,
            client_action_id=action.client_action_id,
            reason=action.reason,
        )
        await record_event(session, case, event, tell_passenger=CLOSED_MESSAGE)
        return await _load_detail(session, case.id)


async def add_note(
    session: AsyncSession, case_id: uuid.UUID, operator_id: uuid.UUID, note: NewNote
) -> InternalNote:
    async with session.begin():
        case = await lock_case(session, case_id)
        saved = await session.scalar(
            select(InternalNote)
            .where(
                InternalNote.author_id == operator_id,
                InternalNote.client_note_id == note.client_note_id,
            )
            .options(joinedload(InternalNote.author))
        )
        if saved is not None:
            _require_same_request(saved.case_id == case.id and saved.content == note.content)
            return saved

        if case.status is CaseStatus.CLOSED:
            raise _case_closed()
        saved = InternalNote(
            case_id=case.id,
            author_id=operator_id,
            client_note_id=note.client_note_id,
            content=note.content,
        )
        session.add(saved)
        case.updated_at = func.now()
        await session.flush()
        await session.refresh(saved, ["author"])
        return saved


async def send_reply(
    session: AsyncSession, case_id: uuid.UUID, operator_id: uuid.UUID, reply: NewReply
) -> Message:
    async with session.begin():
        case = await lock_case(session, case_id)
        saved = await session.scalar(
            select(Message)
            .where(
                Message.sender_id == operator_id,
                Message.client_message_id == reply.client_message_id,
            )
            .options(joinedload(Message.sender))
        )
        if saved is not None:
            _require_same_request(saved.case_id == case.id and saved.content == reply.content)
            return saved

        _require_responsible(case, operator_id)
        saved = Message(
            case_id=case.id,
            seq=case.next_message_seq(),
            sender_type=SenderType.OPERATOR,
            sender_id=operator_id,
            client_message_id=reply.client_message_id,
            content=reply.content,
            status=MessageStatus.COMPLETE,
        )
        session.add(saved)
        await session.flush()
        await session.refresh(saved, ["sender"])
        return saved


def _in_list(
    query: Select[tuple[Case]], case_list: CaseList | None, operator_id: uuid.UUID
) -> Select[tuple[Case]]:
    match case_list:
        case CaseList.WAITING:
            return query.where(Case.status == CaseStatus.WAITING).order_by(Case.created_at, Case.id)
        case CaseList.MINE:
            return query.where(
                Case.status == CaseStatus.IN_PROGRESS, Case.assigned_operator_id == operator_id
            ).order_by(Case.updated_at.desc(), Case.id.desc())
        case CaseList.CLOSED:
            return query.where(Case.status == CaseStatus.CLOSED).order_by(
                Case.closed_at.desc(), Case.id.desc()
            )
        case None:
            return query.order_by(Case.created_at.desc(), Case.id.desc())


def _full_code(typed: str) -> str:
    code = typed.strip().upper().removeprefix("C-")
    return f"C-{int(code)}" if code.isdecimal() else typed


async def _load_detail(session: AsyncSession, case_id: uuid.UUID) -> Case:
    case = await session.scalar(
        select(Case)
        .where(Case.id == case_id)
        .options(*_DETAIL)
        .execution_options(populate_existing=True)
    )
    if case is None:
        raise NotFoundError("case_not_found", f"There is no such case: {case_id}")
    return case


async def _find_event(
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


async def _stop_assistant(session: AsyncSession, case_id: uuid.UUID) -> None:
    running = await session.scalars(
        select(ModelRun.id)
        .join(Message, Message.id == ModelRun.message_id)
        .where(Message.case_id == case_id, ModelRun.status == RunStatus.RUNNING)
        .order_by(ModelRun.id)
    )
    for run_id in running.all():
        run = await lock_model_run(session, run_id)
        await end_run(session, run, RunEndReason.OPERATOR_TOOK_OVER)


async def _cancel_reservations(
    session: AsyncSession, case: Case, operator_id: uuid.UUID, action: CloseCase
) -> None:
    active = await session.execute(
        select(Reservation.id, Reservation.item_id)
        .where(Reservation.case_id == case.id, Reservation.status == ReservationStatus.ACTIVE)
        .order_by(Reservation.id)
    )
    rows = active.all()
    if not rows:
        return
    await lock_items(session, *(item_id for _, item_id in rows))
    for reservation_id, _ in rows:
        reservation = await lock_reservation(session, reservation_id)
        reservation.status = ReservationStatus.CANCELLED
        reservation.cancel_reason = action.reason
        reservation.ended_by_id = operator_id
        reservation.ended_at = func.clock_timestamp()
        event = CaseEvent(
            event_type=EventType.RESERVATION_CANCELLED,
            actor_id=operator_id,
            client_action_id=uuid.uuid5(action.client_action_id, str(reservation_id)),
            reservation_id=reservation_id,
            reason=action.reason,
        )
        await record_event(session, case, event, tell_passenger=CANCELLED_MESSAGE)


def _require_responsible(case: Case, operator_id: uuid.UUID) -> None:
    if case.status is CaseStatus.CLOSED:
        raise _case_closed()
    if case.assigned_operator_id != operator_id:
        raise ForbiddenError("not_responsible", "Only the responsible operator may do this.")


def _require_same_request(is_same: bool) -> None:
    if not is_same:
        raise ConflictError("duplicate_request", "This ID was already used for another request.")


def _case_closed() -> ConflictError:
    return ConflictError("case_closed", "The case is already closed.")
