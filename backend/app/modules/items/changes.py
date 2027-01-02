import uuid

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.db.enums import EventType, ReservationStatus
from app.db.history import find_event, require_same_request
from app.db.locks import lock_items
from app.models import CaseEvent, DriverReport, FoundItem, Reservation, Vehicle
from app.modules.items.inventory import load_item, private_marks
from app.modules.items.schemas import EditReport, ItemDetailResponse, MergeItems


async def edit_report(
    session: AsyncSession, report_id: uuid.UUID, operator_id: uuid.UUID, body: EditReport
) -> ItemDetailResponse:
    async with session.begin():
        item_id = await session.scalar(
            select(DriverReport.item_id).where(DriverReport.id == report_id)
        )
        if item_id is None:
            raise NotFoundError("report_not_found", f"There is no such report: {report_id}")
        (item,) = await lock_items(session, item_id)
        report = await session.get_one(DriverReport, report_id)
        if report.item_id != item.id:
            raise _item_changed()
        marks = await private_marks(session, item.id, operator_id)
        if _is_same(report, marks.get(report.id), body):
            return await load_item(session, item.id, operator_id)
        if item.version != body.item_version:
            raise _item_changed()
        if await session.get(Vehicle, body.vehicle_id) is None:
            raise NotFoundError("vehicle_not_found", "There is no such vehicle.")

        report.vehicle_id = body.vehicle_id
        report.item_type = body.item_type
        report.description = body.description
        report.found_place = body.found_place
        report.found_at = body.found_at
        report.private_mark = body.private_mark
        item.updated_at = func.now()
        await session.flush()
        return await load_item(session, item.id, operator_id)


async def merge_items(
    session: AsyncSession, item_id: uuid.UUID, operator_id: uuid.UUID, body: MergeItems
) -> ItemDetailResponse:
    if item_id == body.other_item_id:
        raise ConflictError("same_item", "An item cannot be merged with itself.")
    async with session.begin():
        target, source = await lock_items(session, item_id, body.other_item_id)
        done = await find_event(session, operator_id, body.client_action_id, EventType.ITEMS_MERGED)
        if done is not None:
            require_same_request({done.item_id, done.target_item_id} == {target.id, source.id})
            return await load_item(session, item_id, operator_id)
        if target.is_merged or source.is_merged:
            raise _item_changed()

        held = set(
            await session.scalars(
                select(Reservation.item_id).where(
                    Reservation.item_id.in_((target.id, source.id)),
                    Reservation.status != ReservationStatus.CANCELLED,
                )
            )
        )
        if len(held) > 1:
            raise ConflictError("both_items_reserved", "Cancel one of the two reservations first.")
        if source.id in held:
            target, source = source, target
        await _move(session, source, target, operator_id)
        session.add(
            CaseEvent(
                event_type=EventType.ITEMS_MERGED,
                actor_id=operator_id,
                client_action_id=body.client_action_id,
                item_id=source.id,
                target_item_id=target.id,
            )
        )
        await session.flush()
        return await load_item(session, target.id, operator_id)


async def _move(
    session: AsyncSession, source: FoundItem, target: FoundItem, operator_id: uuid.UUID
) -> None:
    await session.execute(
        update(DriverReport)
        .where(DriverReport.item_id == source.id)
        .values(item_id=target.id, updated_at=DriverReport.updated_at)
    )
    await session.execute(
        update(FoundItem)
        .where(FoundItem.merged_into_id == source.id)
        .values(merged_into_id=target.id)
    )
    source.merged_into_id = target.id
    source.merged_at = func.now()
    source.merged_by_id = operator_id
    target.updated_at = func.now()
    await session.flush()


def _is_same(report: DriverReport, private_mark: str | None, body: EditReport) -> bool:
    return (
        report.vehicle_id,
        report.item_type,
        report.description,
        report.found_place,
        report.found_at,
        private_mark,
    ) == (
        body.vehicle_id,
        body.item_type,
        body.description,
        body.found_place,
        body.found_at,
        body.private_mark,
    )


def _item_changed() -> ConflictError:
    return ConflictError("item_changed", "The item changed in the meantime. Load it again.")
