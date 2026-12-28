"""Lock rows before checking and changing them, always in the same order.

    case, items, reservation, AI run

Two transactions that follow one order wait for each other. With different orders they block each
other until PostgreSQL stops one. These helpers therefore refuse to go back in the order.

Every helper returns the newest version of the row and holds it until the transaction ends.
"""

import uuid
from enum import IntEnum
from typing import Any

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession, AsyncSessionTransaction

from app.core.errors import NotFoundError
from app.models import Case, FoundItem, ModelRun, Reservation


class LockOrder(IntEnum):
    CASE = 1
    ITEMS = 2
    RESERVATION = 3
    MODEL_RUN = 4


class LockOrderError(RuntimeError):
    """A mistake in the code. Lock everything the transaction needs in the agreed order."""


async def lock_case(session: AsyncSession, case_id: uuid.UUID) -> Case:
    _enter(session, LockOrder.CASE)
    case = await session.scalar(_for_update(select(Case).where(Case.id == case_id)))
    if case is None:
        raise NotFoundError("case_not_found", "There is no such case.")
    return case


async def lock_items(session: AsyncSession, *item_ids: uuid.UUID) -> list[FoundItem]:
    """Lock one or more items in one call. They come back in the order they were asked for."""
    _enter(session, LockOrder.ITEMS)
    query = select(FoundItem).where(FoundItem.id.in_(item_ids)).order_by(FoundItem.id)
    found = {item.id: item for item in await session.scalars(_for_update(query))}
    if missing := set(item_ids) - found.keys():
        raise NotFoundError("item_not_found", f"There is no such item: {missing.pop()}")
    return [found[item_id] for item_id in item_ids]


async def lock_reservation(session: AsyncSession, reservation_id: uuid.UUID) -> Reservation:
    _enter(session, LockOrder.RESERVATION)
    query = select(Reservation).where(Reservation.id == reservation_id)
    reservation = await session.scalar(_for_update(query))
    if reservation is None:
        raise NotFoundError("reservation_not_found", "There is no such reservation.")
    return reservation


async def lock_model_run(session: AsyncSession, run_id: uuid.UUID) -> ModelRun:
    """Lock an AI run. Check its owner and lease in a separate statement after this one."""
    _enter(session, LockOrder.MODEL_RUN)
    run = await session.scalar(_for_update(select(ModelRun).where(ModelRun.id == run_id)))
    if run is None:
        raise NotFoundError("run_not_found", "There is no such AI run.")
    return run


def _for_update[Row: tuple[Any, ...]](query: Select[Row]) -> Select[Row]:
    # populate_existing replaces a copy that this session loaded earlier, before it had the lock.
    return query.with_for_update().execution_options(populate_existing=True)


def _enter(session: AsyncSession, step: LockOrder) -> None:
    transaction = session.get_transaction()
    if transaction is None:
        raise LockOrderError("Lock rows inside a transaction: async with session.begin()")
    last_transaction, last_step = session.info.get("last_lock", (None, LockOrder.CASE))
    if _is_same(transaction, last_transaction):
        if step < last_step:
            raise LockOrderError(f"Lock {step.name} before {last_step.name}")
        if step is last_step is LockOrder.ITEMS:
            raise LockOrderError("Lock all items in one call, so that they are locked in order")
    session.info["last_lock"] = (transaction, step)


def _is_same(transaction: AsyncSessionTransaction, other: AsyncSessionTransaction | None) -> bool:
    return other is not None and transaction.sync_transaction is other.sync_transaction
