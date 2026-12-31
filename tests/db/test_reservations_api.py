from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, ConflictError, ForbiddenError, NotFoundError
from app.db.engine import Database
from app.db.enums import ReservationStatus, UserRole
from app.modules.auth.schemas import UserResponse
from app.modules.reservations import service
from app.modules.reservations.schemas import CancelRequest, DeliverRequest, ReserveRequest
from tests.db.records import FOUND_AT, Records


@pytest.fixture
async def session(database: Database) -> AsyncIterator[AsyncSession]:
    async with database.request_sessions() as database_session:
        yield database_session


def operator(user_id: uuid.UUID) -> UserResponse:
    return UserResponse(
        id=user_id, username="operator", full_name="Operator", role=UserRole.OPERATOR
    )


async def assigned_case(records: Records, operator_id: uuid.UUID, **changes: object) -> uuid.UUID:
    return await records.case(assigned_operator_id=operator_id, **changes)


def reserve_request(item_id: uuid.UUID) -> ReserveRequest:
    return ReserveRequest(
        item_id=item_id,
        reserve_reason="The passenger confirmed the identifying mark.",
        client_action_id=uuid.uuid4(),
    )


def cancel_request() -> CancelRequest:
    return CancelRequest(
        reason="The passenger could not collect it.", client_action_id=uuid.uuid4()
    )


def deliver_request() -> DeliverRequest:
    return DeliverRequest(client_action_id=uuid.uuid4())


async def test_reserve_available_item_and_record_history(
    session: AsyncSession, records: Records
) -> None:
    operator_id = await records.user()
    case_id = await assigned_case(records, operator_id)
    item_id = await records.item()

    reservation = await service.reserve(
        session, case_id, operator(operator_id), reserve_request(item_id)
    )

    assert reservation.case_id == case_id
    assert reservation.item_id == item_id
    assert reservation.status is ReservationStatus.ACTIVE
    event = await records.web.fetchrow(
        "SELECT event_type, reason FROM case_events WHERE reservation_id = $1", reservation.id
    )
    assert event is not None
    assert tuple(event) == ("reserved", "The passenger confirmed the identifying mark.")


async def test_reserve_rejects_missing_rows_and_unassigned_operator(
    session: AsyncSession, records: Records
) -> None:
    operator_id, other_id = await records.user(), await records.user()
    case_id = await assigned_case(records, other_id)
    item_id = await records.item()

    with pytest.raises(ForbiddenError):
        await service.reserve(session, case_id, operator(operator_id), reserve_request(item_id))
    with pytest.raises(NotFoundError):
        await service.reserve(
            session, uuid.uuid4(), operator(operator_id), reserve_request(item_id)
        )
    with pytest.raises(NotFoundError):
        await service.reserve(session, case_id, operator(other_id), reserve_request(uuid.uuid4()))


async def test_reserve_rejects_closed_case_and_live_item(
    session: AsyncSession, records: Records
) -> None:
    operator_id = await records.user()
    closed_case = await assigned_case(
        records,
        operator_id,
        status="closed",
        close_outcome="not_delivered",
        close_reason="No match",
        closed_at=FOUND_AT,
    )
    item_id = await records.item()

    with pytest.raises(ConflictError):
        await service.reserve(session, closed_case, operator(operator_id), reserve_request(item_id))

    case_id = await assigned_case(records, operator_id)
    await records.reservation(item_id, case_id)
    with pytest.raises(ConflictError):
        await service.reserve(session, case_id, operator(operator_id), reserve_request(item_id))


async def test_reserve_rejects_concurrent_claim_for_same_item(
    database: Database, records: Records
) -> None:
    item_id = await records.item()
    operators = [await records.user(), await records.user()]
    cases = [await assigned_case(records, person) for person in operators]

    async def attempt(index: int) -> object:
        async with database.request_sessions() as session:
            try:
                return await service.reserve(
                    session, cases[index], operator(operators[index]), reserve_request(item_id)
                )
            except AppError as error:
                return error

    outcomes = await asyncio.gather(attempt(0), attempt(1))
    assert sum(not isinstance(value, AppError) for value in outcomes) == 1
    assert sum(isinstance(value, ConflictError) for value in outcomes) == 1
    assert (
        await records.web.fetchval(
            "SELECT count(*) FROM reservations WHERE item_id = $1 AND status <> 'cancelled'",
            item_id,
        )
        == 1
    )


async def test_cancel_active_reservation_releases_item_and_records_reason(
    session: AsyncSession, records: Records
) -> None:
    operator_id = await records.user()
    case_id = await assigned_case(records, operator_id)
    item_id = await records.item()
    reservation_id = await records.reservation(item_id, case_id)

    reservation = await service.cancel(
        session, case_id, reservation_id, operator(operator_id), cancel_request()
    )

    assert reservation.status is ReservationStatus.CANCELLED
    assert reservation.cancel_reason == "The passenger could not collect it."
    assert reservation.ended_at is not None
    assert reservation.ended_by_id == operator_id
    event = await records.web.fetchrow(
        "SELECT event_type, reason FROM case_events WHERE reservation_id = $1", reservation_id
    )
    assert event is not None
    assert tuple(event) == ("reservation_cancelled", "The passenger could not collect it.")
    replacement = await service.reserve(
        session, case_id, operator(operator_id), reserve_request(item_id)
    )
    assert replacement.status is ReservationStatus.ACTIVE


async def test_cancel_rejects_blank_reason_wrong_case_and_ended_reservation(
    session: AsyncSession, records: Records
) -> None:
    with pytest.raises(ValidationError):
        CancelRequest(reason="  ", client_action_id=uuid.uuid4())

    operator_id, other_operator = await records.user(), await records.user()
    case_id = await assigned_case(records, operator_id)
    other_case = await assigned_case(records, other_operator)
    reservation_id = await records.reservation(await records.item(), case_id)

    with pytest.raises(ForbiddenError):
        await service.cancel(
            session, case_id, reservation_id, operator(other_operator), cancel_request()
        )
    with pytest.raises(NotFoundError):
        await service.cancel(
            session, other_case, reservation_id, operator(other_operator), cancel_request()
        )

    await records.end_reservation(reservation_id, "delivered")
    with pytest.raises(ConflictError):
        await service.cancel(
            session, case_id, reservation_id, operator(operator_id), cancel_request()
        )


async def test_deliver_closes_case_and_records_delivery_and_close(
    session: AsyncSession, records: Records
) -> None:
    operator_id = await records.user()
    case_id = await assigned_case(records, operator_id)
    reservation_id = await records.reservation(await records.item(), case_id)
    request = deliver_request()

    reservation = await service.deliver(
        session, case_id, reservation_id, operator(operator_id), request
    )

    assert reservation.status is ReservationStatus.DELIVERED
    assert reservation.ended_by_id == operator_id
    assert reservation.ended_at is not None
    case = await records.web.fetchrow(
        "SELECT status, close_outcome, closed_at FROM cases WHERE id = $1", case_id
    )
    assert case is not None
    assert (case["status"], case["close_outcome"]) == ("closed", "delivered")
    assert case["closed_at"] is not None
    events = await records.web.fetch(
        "SELECT event_type FROM case_events WHERE case_id = $1 ORDER BY event_type", case_id
    )
    assert [event["event_type"] for event in events] == ["closed", "delivered"]


async def test_delivery_rejects_wrong_case_operator_and_duplicate(
    session: AsyncSession, records: Records
) -> None:
    operator_id, other_operator = await records.user(), await records.user()
    case_id = await assigned_case(records, operator_id)
    other_case = await assigned_case(records, other_operator)
    reservation_id = await records.reservation(await records.item(), case_id)

    with pytest.raises(ForbiddenError):
        await service.deliver(
            session, case_id, reservation_id, operator(other_operator), deliver_request()
        )
    with pytest.raises(NotFoundError):
        await service.deliver(
            session, other_case, reservation_id, operator(other_operator), deliver_request()
        )

    await service.deliver(
        session, case_id, reservation_id, operator(operator_id), deliver_request()
    )
    with pytest.raises(ConflictError):
        await service.deliver(
            session, case_id, reservation_id, operator(operator_id), deliver_request()
        )


async def test_delivery_rolls_back_when_history_event_conflicts(
    session: AsyncSession, records: Records
) -> None:
    operator_id = await records.user()
    case_id = await assigned_case(records, operator_id)
    reservation_id = await records.reservation(await records.item(), case_id)
    await records.event(
        "delivered", actor_id=operator_id, case_id=case_id, reservation_id=reservation_id
    )

    with pytest.raises(IntegrityError):
        await service.deliver(
            session, case_id, reservation_id, operator(operator_id), deliver_request()
        )

    assert await records.value("reservations", "status", reservation_id) == "active"
    assert await records.value("cases", "status", case_id) == "in_progress"


async def test_concurrent_cancel_and_delivery_leave_one_final_state(
    database: Database, records: Records
) -> None:
    operator_id = await records.user()
    case_id = await assigned_case(records, operator_id)
    reservation_id = await records.reservation(await records.item(), case_id)

    async def cancel_attempt() -> object:
        async with database.request_sessions() as session:
            try:
                return await service.cancel(
                    session, case_id, reservation_id, operator(operator_id), cancel_request()
                )
            except AppError as error:
                return error

    async def deliver_attempt() -> object:
        async with database.request_sessions() as session:
            try:
                return await service.deliver(
                    session, case_id, reservation_id, operator(operator_id), deliver_request()
                )
            except AppError as error:
                return error

    outcomes = await asyncio.gather(cancel_attempt(), deliver_attempt())
    assert sum(not isinstance(value, AppError) for value in outcomes) == 1
    assert sum(isinstance(value, ConflictError) for value in outcomes) == 1
    assert await records.value("reservations", "status", reservation_id) in {
        "cancelled",
        "delivered",
    }
