import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.db.enums import CaseStatus, CloseOutcome, EventType, ReservationStatus
from app.db.history import record_event
from app.db.locks import lock_case, lock_items, lock_reservation
from app.db.rules import broken_rule
from app.models import Case, CaseEvent, Reservation
from app.modules.auth.schemas import UserResponse
from app.modules.reservations.schemas import (
    CancelRequest,
    DeliverRequest,
    ReservationResponse,
    ReserveRequest,
)


async def reserve(
    session: AsyncSession, case_id: uuid.UUID, operator: UserResponse, request: ReserveRequest
) -> ReservationResponse:
    try:
        async with session.begin():
            case = await lock_case(session, case_id)
            _check_operator_case(case, operator)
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
                tell_passenger="A found item has been reserved for your case.",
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
            tell_passenger="The item reservation for your case was cancelled.",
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
            tell_passenger="Your found item has been delivered.",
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


def _check_operator_case(case: Case, operator: UserResponse) -> None:
    if case.assigned_operator_id != operator.id:
        raise ForbiddenError("case_not_assigned", "This case is not assigned to this operator.")
    if case.status is not CaseStatus.IN_PROGRESS:
        raise ConflictError("case_not_open", "The case is not open for this operation.")


def _check_operator(case: Case, operator: UserResponse) -> None:
    if case.assigned_operator_id != operator.id:
        raise ForbiddenError("case_not_assigned", "This case is not assigned to this operator.")
