"""The lock helpers wait, return fresh data and insist on one order."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import TYPE_CHECKING

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.db.engine import Database
from app.db.enums import CaseStatus
from app.db.locks import (
    LockOrderError,
    lock_case,
    lock_items,
    lock_model_run,
    lock_reservation,
)
from app.models import Case
from tests.db.records import Records

if TYPE_CHECKING:
    from tests.db.conftest import Connect, Connection

type Lock = Callable[[AsyncSession, uuid.UUID], Awaitable[object]]


@pytest.fixture
async def session(database: Database, records: Records) -> AsyncIterator[AsyncSession]:
    async with database.request_sessions() as session:
        yield session


async def test_locked_case_is_fresh_even_if_it_was_loaded_before(
    session: AsyncSession, records: Records
) -> None:
    case_id, new_operator = await records.case(), await records.user()

    async with session.begin():
        seen_first = await session.get_one(Case, case_id)
        await records.set("cases", case_id, assigned_operator_id=new_operator)

        locked = await lock_case(session, case_id)

        assert locked is seen_first
        assert locked.assigned_operator_id == new_operator


async def test_second_transaction_waits_and_then_sees_the_change(
    database: Database, records: Records
) -> None:
    case_id = await records.case(status="waiting")
    operators = [await records.user(), await records.user()]
    accepted: list[uuid.UUID] = []

    async def accept(operator: uuid.UUID) -> None:
        async with database.request_sessions() as session, session.begin():
            case = await lock_case(session, case_id)
            if case.assigned_operator_id is None:
                await asyncio.sleep(0.05)  # time for the other one to arrive and wait
                case.status, case.assigned_operator_id = CaseStatus.IN_PROGRESS, operator
                accepted.append(operator)

    await asyncio.gather(*(accept(operator) for operator in operators))

    assert len(accepted) == 1
    assert await records.value("cases", "assigned_operator_id", case_id) == accepted[0]


@pytest.mark.parametrize("reverse", [False, True])
async def test_items_are_locked_in_one_fixed_order(
    session: AsyncSession, records: Records, connect: Connect, *, reverse: bool
) -> None:
    """While it waits for the lower ID, it must not hold the higher one yet.

    Two requests for the same items, in opposite order, would otherwise block each other.
    """
    low, high = sorted([await records.item(), await records.item()])
    asked_for = [high, low] if reverse else [low, high]
    observer = await connect("app_user")
    lock_if_free = "SELECT id FROM found_items WHERE id = $1 FOR UPDATE SKIP LOCKED"

    async def lock_both() -> list[uuid.UUID]:
        async with session.begin():
            return [item.id for item in await lock_items(session, *asked_for)]

    async with records.web.transaction():
        await records.web.execute(lock_if_free, low)
        waiting = asyncio.create_task(lock_both())
        await until_someone_waits(observer)
        high_is_free = await observer.fetchval(lock_if_free, high) == high

    assert high_is_free
    assert await waiting == asked_for


async def until_someone_waits(observer: Connection) -> None:
    """Return as soon as another session of the web role waits for a row."""
    for _ in range(500):
        if await observer.fetchval(
            "SELECT count(*) FROM pg_stat_activity WHERE usename = current_user "
            "AND cardinality(pg_blocking_pids(pid)) > 0"
        ):
            return
        await asyncio.sleep(0.01)
    pytest.fail("Nothing waited, so this test proves nothing.")


@pytest.mark.parametrize(
    ("lock", "code"),
    [
        (lock_case, "case_not_found"),
        (lock_items, "item_not_found"),
        (lock_reservation, "reservation_not_found"),
        (lock_model_run, "run_not_found"),
    ],
)
async def test_missing_row_is_not_found(session: AsyncSession, lock: Lock, code: str) -> None:
    async with session.begin():
        with pytest.raises(NotFoundError) as caught:
            await lock(session, uuid.uuid4())

    assert caught.value.code == code


async def test_one_missing_item_of_two_is_not_found(
    session: AsyncSession, records: Records
) -> None:
    item = await records.item()

    async with session.begin():
        with pytest.raises(NotFoundError):
            await lock_items(session, item, uuid.uuid4())


async def test_agreed_order_works_and_going_back_is_refused(
    session: AsyncSession, records: Records
) -> None:
    case, other_case, item = await records.case(), await records.case(), await records.item()
    reservation = await records.reservation(item, case)
    run = await records.run()

    async with session.begin():
        await lock_case(session, case)
        await lock_items(session, item)
        await lock_reservation(session, reservation)
        await lock_model_run(session, run)
        for lock, row in ((lock_case, other_case), (lock_items, item)):
            with pytest.raises(LockOrderError, match="before MODEL_RUN"):
                await lock(session, row)

    async with session.begin():  # a new transaction starts from the beginning
        await lock_case(session, other_case)


async def test_items_must_be_locked_in_one_call(session: AsyncSession, records: Records) -> None:
    first, second = await records.item(), await records.item()

    async with session.begin():
        await lock_items(session, first)
        with pytest.raises(LockOrderError, match="in one call"):
            await lock_items(session, second)


async def test_lock_without_a_transaction_is_refused(
    session: AsyncSession, records: Records
) -> None:
    case = await records.case()

    with pytest.raises(LockOrderError, match="inside a transaction"):
        await lock_case(session, case)
