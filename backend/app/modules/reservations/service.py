import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.db.enums import (
    CaseStatus,
    CloseOutcome,
    EventType,
    ReservationStatus,
    SenderType,
)
from app.db.history import find_event, record_event, require_same_request
from app.db.locks import lock_case, lock_items, lock_reservation
from app.db.rules import broken_rule
from app.models import Case, CaseEvent, Message, Reservation
from app.modules.auth.schemas import UserResponse
from app.modules.reservations.schemas import (
    CancelRequest,
    DeliverRequest,
    ReservationResponse,
    ReserveRequest,
)

RESERVED_MESSAGE = "یک وسیلۀ پیداشده برای پروندۀ شما رزرو شد."
CANCELLED_MESSAGE = "رزرو وسیله برای پروندۀ شما لغو شد."
DELIVERED_MESSAGE = "وسیلۀ شما تحویل داده شد و پرونده بسته شد."
OTHER_ITEM_DELIVERED = "وسیلۀ دیگری برای این پرونده تحویل داده شد."


async def reserve(
    session: AsyncSession, case_id: uuid.UUID, operator: UserResponse, request: ReserveRequest
) -> ReservationResponse:
    try:
        async with session.begin():
            case = await lock_case(session, case_id)
            done = await _find_reservation(
                session, operator.id, request.client_action_id, EventType.RESERVED
            )
            if done is not None:
                require_same_request(
                    done.case_id == case.id
                    and done.item_id == request.item_id
                    and done.reserve_reason == request.reserve_reason
                )
                return ReservationResponse.model_validate(done)

            _check_operator_case(case, operator)
            await _check_seen(session, case, request.last_seen_message_id)
            item = (await lock_items(session, request.item_id))[0]
            if item.is_merged:
                raise ConflictError("item_merged", "A merged item cannot be reserved.")
            live = await session.scalar(
                select(Reservation.id).where(
                    Reservation.item_id == item.id,
                    Reservation.status != ReservationStatus.CANCELLED,
                )
            )
            if live is not None:
                raise ConflictError("item_already_reserved", "The item is already reserved.")
            reservation = Reservation(
                item_id=item.id,
                case_id=case.id,
                reserve_reason=request.reserve_reason,
                reserved_by_id=operator.id,
            )
            session.add(reservation)
            await session.flush()
            await record_event(
                session,
                case,
                CaseEvent(
                    event_type=EventType.RESERVED,
                    actor_id=operator.id,
                    client_action_id=request.client_action_id,
                    reservation_id=reservation.id,
                    reason=request.reserve_reason,
                ),
                tell_passenger=RESERVED_MESSAGE,
            )
            response = ReservationResponse.model_validate(reservation)
    except IntegrityError as error:
        if broken_rule(error) == "uq_reservations_one_live_per_item":
            raise ConflictError("item_already_reserved", "The item is already reserved.") from None
        raise
    return response


async def cancel(
    session: AsyncSession,
    case_id: uuid.UUID,
    reservation_id: uuid.UUID,
    operator: UserResponse,
    request: CancelRequest,
) -> ReservationResponse:
    async with session.begin():
        case = await lock_case(session, case_id)
        done = await _find_reservation(
            session, operator.id, request.client_action_id, EventType.RESERVATION_CANCELLED
        )
        if done is not None:
            require_same_request(
                done.case_id == case.id
                and done.id == reservation_id
                and done.cancel_reason == request.reason
            )
            return ReservationResponse.model_validate(done)

        _check_operator(case, operator)
        reservation = await session.scalar(
            select(Reservation).where(
                Reservation.id == reservation_id, Reservation.case_id == case.id
            )
        )
        if reservation is None:
            raise NotFoundError(
                "reservation_not_found", "There is no such reservation for this case."
            )
        item = (await lock_items(session, reservation.item_id))[0]
        reservation = await lock_reservation(session, reservation_id)
        if reservation.case_id != case.id:
            raise NotFoundError(
                "reservation_not_found", "There is no such reservation for this case."
            )
        if reservation.item_id != item.id or item.is_merged:
            raise ConflictError("item_changed", "The reserved item changed.")
        if reservation.status is not ReservationStatus.ACTIVE:
            raise ConflictError("reservation_ended", "The reservation is no longer active.")
        reservation.status = ReservationStatus.CANCELLED
        reservation.cancel_reason = request.reason
        reservation.ended_by_id = operator.id
        reservation.ended_at = func.clock_timestamp()
        await record_event(
            session,
            case,
            CaseEvent(
                event_type=EventType.RESERVATION_CANCELLED,
                actor_id=operator.id,
                client_action_id=request.client_action_id,
                reservation_id=reservation.id,
                reason=request.reason,
            ),
            tell_passenger=CANCELLED_MESSAGE,
        )
        await session.refresh(reservation)
        response = ReservationResponse.model_validate(reservation)
    return response


async def deliver(
    session: AsyncSession,
    case_id: uuid.UUID,
    reservation_id: uuid.UUID,
    operator: UserResponse,
    request: DeliverRequest,
) -> ReservationResponse:
    async with session.begin():
        case = await lock_case(session, case_id)
        done = await _find_reservation(
            session, operator.id, request.client_action_id, EventType.DELIVERED
        )
        if done is not None:
            require_same_request(done.case_id == case.id and done.id == reservation_id)
            return ReservationResponse.model_validate(done)

        _check_operator_case(case, operator)
        reservation = await session.scalar(
            select(Reservation).where(
                Reservation.id == reservation_id, Reservation.case_id == case.id
            )
        )
        if reservation is None:
            raise NotFoundError(
                "reservation_not_found", "There is no such reservation for this case."
            )
        others = await active_reservations(session, case.id, besides=reservation_id)
        item, *_ = await lock_items(
            session, reservation.item_id, *(other.item_id for other in others)
        )
        reservation = await lock_reservation(session, reservation_id)
        if reservation.case_id != case.id:
            raise NotFoundError(
                "reservation_not_found", "There is no such reservation for this case."
            )
        if reservation.item_id != item.id or item.is_merged:
            raise ConflictError("item_changed", "The reserved item changed.")
        if reservation.status is not ReservationStatus.ACTIVE:
            raise ConflictError("reservation_ended", "The reservation is no longer active.")
        for other in others:
            await cancel_locked(
                session, case, other.id, operator.id, request.client_action_id, OTHER_ITEM_DELIVERED
            )
        reservation.status = ReservationStatus.DELIVERED
        reservation.ended_by_id = operator.id
        reservation.ended_at = func.clock_timestamp()
        case.status = CaseStatus.CLOSED
        case.close_outcome = CloseOutcome.DELIVERED
        case.close_reason = None
        case.closed_at = func.clock_timestamp()
        await record_event(
            session,
            case,
            CaseEvent(
                event_type=EventType.DELIVERED,
                actor_id=operator.id,
                client_action_id=request.client_action_id,
                reservation_id=reservation.id,
            ),
            tell_passenger=DELIVERED_MESSAGE,
        )
        await record_event(
            session,
            case,
            CaseEvent(
                event_type=EventType.CLOSED,
                actor_id=operator.id,
                client_action_id=request.client_action_id,
            ),
            tell_passenger=None,
        )
        await session.refresh(reservation)
        response = ReservationResponse.model_validate(reservation)
    return response


async def active_reservations(
    session: AsyncSession, case_id: uuid.UUID, *, besides: uuid.UUID | None = None
) -> Sequence[Reservation]:
    query = (
        select(Reservation)
        .where(Reservation.case_id == case_id, Reservation.status == ReservationStatus.ACTIVE)
        .order_by(Reservation.id)
    )
    if besides is not None:
        query = query.where(Reservation.id != besides)
    return (await session.scalars(query)).all()


async def cancel_locked(
    session: AsyncSession,
    case: Case,
    reservation_id: uuid.UUID,
    operator_id: uuid.UUID,
    action_id: uuid.UUID,
    reason: str,
) -> None:
    reservation = await lock_reservation(session, reservation_id)
    reservation.status = ReservationStatus.CANCELLED
    reservation.cancel_reason = reason
    reservation.ended_by_id = operator_id
    reservation.ended_at = func.clock_timestamp()
    event = CaseEvent(
        event_type=EventType.RESERVATION_CANCELLED,
        actor_id=operator_id,
        client_action_id=uuid.uuid5(action_id, str(reservation_id)),
        reservation_id=reservation_id,
        reason=reason,
    )
    await record_event(session, case, event, tell_passenger=CANCELLED_MESSAGE)


async def _check_seen(
    session: AsyncSession, case: Case, last_seen_message_id: uuid.UUID | None
) -> None:
    if last_seen_message_id is None:
        return
    newest = await session.scalar(
        select(Message.id)
        .where(Message.case_id == case.id, Message.sender_type == SenderType.PASSENGER)
        .order_by(Message.seq.desc())
        .limit(1)
    )
    if newest != last_seen_message_id:
        raise ConflictError("new_passenger_message", "The passenger has written something new.")


async def _find_reservation(
    session: AsyncSession, operator_id: uuid.UUID, action_id: uuid.UUID, event_type: EventType
) -> Reservation | None:
    event = await find_event(session, operator_id, action_id, event_type)
    return None if event is None else await session.get(Reservation, event.reservation_id)


def _check_operator_case(case: Case, operator: UserResponse) -> None:
    if case.assigned_operator_id != operator.id:
        raise ForbiddenError("case_not_assigned", "This case is not assigned to this operator.")
    if case.status is not CaseStatus.IN_PROGRESS:
        raise ConflictError("case_not_open", "The case is not open for this operation.")


def _check_operator(case: Case, operator: UserResponse) -> None:
    if case.assigned_operator_id != operator.id:
        raise ForbiddenError("case_not_assigned", "This case is not assigned to this operator.")
