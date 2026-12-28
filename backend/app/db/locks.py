"""Lock rows before checking and changing them, always in the same order.

    case, items, reservation, AI run

Two transactions that follow one order wait for each other. With different orders they block each
other until PostgreSQL stops one. These helpers therefore refuse to go back in the order.

Every helper returns the newest version of the row and holds it until the transaction ends. It
raises ``NotFoundError`` if there is no such row.
"""

import uuid
from collections.abc import Collection, Sequence
from enum import IntEnum

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.db.base import HasId
from app.models import Case, FoundItem, ModelRun, Reservation


class LockOrder(IntEnum):
    CASE = 1
    ITEMS = 2
    RESERVATION = 3
    MODEL_RUN = 4


_NOT_FOUND = {
    LockOrder.CASE: ("case_not_found", "case"),
    LockOrder.ITEMS: ("item_not_found", "item"),
    LockOrder.RESERVATION: ("reservation_not_found", "reservation"),
    LockOrder.MODEL_RUN: ("run_not_found", "AI run"),
}


class LockOrderError(RuntimeError):
    """A mistake in the code. Lock everything the transaction needs in the agreed order."""


async def lock_case(session: AsyncSession, case_id: uuid.UUID) -> Case:
    return await _lock_row(session, LockOrder.CASE, Case, case_id)


async def lock_items(session: AsyncSession, *item_ids: uuid.UUID) -> list[FoundItem]:
    """Lock one or more items in one call. They come back in the order they were asked for."""
    found = {row.id: row for row in await _lock(session, LockOrder.ITEMS, FoundItem, item_ids)}
    return [found[item_id] for item_id in item_ids]


async def lock_reservation(session: AsyncSession, reservation_id: uuid.UUID) -> Reservation:
    return await _lock_row(session, LockOrder.RESERVATION, Reservation, reservation_id)


async def lock_model_run(session: AsyncSession, run_id: uuid.UUID) -> ModelRun:
    """Lock an AI run. Only the owner may write its result, so use ``app.db.leases`` for that."""
    return await _lock_row(session, LockOrder.MODEL_RUN, ModelRun, run_id)


async def _lock_row[M: HasId](
    session: AsyncSession, step: LockOrder, model: type[M], row_id: uuid.UUID
) -> M:
    (row,) = await _lock(session, step, model, [row_id])
    return row


async def _lock[M: HasId](
    session: AsyncSession, step: LockOrder, model: type[M], row_ids: Collection[uuid.UUID]
) -> Sequence[M]:
    _enter(session, step)
    query = (
        select(model)
        .where(model.id.in_(row_ids))
        .order_by(model.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    rows = (await session.scalars(query)).all()
    if missing := set(row_ids) - {row.id for row in rows}:
        code, name = _NOT_FOUND[step]
        raise NotFoundError(code, f"There is no such {name}: {missing.pop()}")
    return rows


def _enter(session: AsyncSession, step: LockOrder) -> None:
    transaction = session.get_transaction()
    if transaction is None:
        raise LockOrderError("Lock rows inside a transaction: async with session.begin()")
    # The asynchronous object is a new wrapper on every call, so remember the one behind it.
    current = transaction.sync_transaction
    last_transaction, last_step = session.info.get("last_lock", (None, step))
    if current is last_transaction:
        if step < last_step:
            raise LockOrderError(f"Lock {step.name} before {last_step.name}")
        if step is last_step is LockOrder.ITEMS:
            raise LockOrderError("Lock all items in one call, so that they are locked in order")
    session.info["last_lock"] = (current, step)
