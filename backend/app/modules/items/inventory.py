import uuid
from collections.abc import Sequence

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload
from sqlalchemy.orm.strategy_options import _AbstractLoad

from app.core.errors import NotFoundError
from app.db.enums import ItemType, ReservationStatus
from app.models import Case, DriverReport, FoundItem, Reservation, Vehicle
from app.modules.items.matching import find_matches
from app.modules.items.schemas import (
    PLATE_SOURCE,
    PLATE_TARGET,
    ItemDetailResponse,
    ItemReservationResponse,
    ItemStatus,
    ItemSummaryResponse,
    MarkedReportResponse,
    ReportResponse,
    normalize_text,
)

_REPORTS = selectinload(FoundItem.reports).options(
    joinedload(DriverReport.vehicle), joinedload(DriverReport.created_by)
)
_PEOPLE: tuple[_AbstractLoad, ...] = (
    joinedload(Reservation.case).joinedload(Case.assigned_operator),
    joinedload(Reservation.reserved_by),
    joinedload(Reservation.ended_by),
)


async def list_items(
    session: AsyncSession,
    *,
    tracking_code: str | None,
    vehicle: str | None,
    item_type: ItemType | None,
    status: ItemStatus | None,
    limit: int,
    offset: int,
) -> tuple[list[ItemSummaryResponse], int]:
    query = select(FoundItem).where(FoundItem.merged_into_id.is_(None))
    wanted: list[ColumnElement[bool]] = []
    if tracking_code is not None:
        wanted.append(DriverReport.tracking_code == _full_code(tracking_code))
    if vehicle is not None:
        wanted.append(DriverReport.vehicle_id.in_(_vehicles_like(vehicle)))
    if item_type is not None:
        wanted.append(DriverReport.item_type == item_type)
    if wanted:
        query = query.where(FoundItem.id.in_(select(DriverReport.item_id).where(*wanted)))
    if status is not None:
        query = query.where(_has_status(status))
    async with session.begin():
        items = await session.scalars(
            query.options(
                _REPORTS,
                selectinload(
                    FoundItem.reservations.and_(Reservation.status != ReservationStatus.CANCELLED)
                ).options(*_PEOPLE),
            )
            .order_by(FoundItem.created_at.desc(), FoundItem.id.desc())
            .limit(limit)
            .offset(offset)
        )
        matching = query.with_only_columns(FoundItem.id).subquery()
        total = await session.scalar(select(func.count()).select_from(matching))
        return [_summarize(item) for item in items], total or 0


async def get_item(
    session: AsyncSession, item_id: uuid.UUID, operator_id: uuid.UUID
) -> ItemDetailResponse:
    async with session.begin():
        return await load_item(session, item_id, operator_id)


async def load_item(
    session: AsyncSession, item_id: uuid.UUID, operator_id: uuid.UUID
) -> ItemDetailResponse:
    current_id = select(func.coalesce(FoundItem.merged_into_id, FoundItem.id)).where(
        FoundItem.id == item_id
    )
    item = await session.scalar(
        select(FoundItem)
        .where(FoundItem.id == current_id.scalar_subquery())
        .options(_REPORTS)
        .execution_options(populate_existing=True)
    )
    if item is None:
        raise NotFoundError("item_not_found", f"There is no such item: {item_id}")
    reservations = await _reservations_of(session, item.id)
    live = _live(reservations)
    marks = await private_marks(session, item.id, operator_id)
    return ItemDetailResponse(
        id=item.id,
        version=item.version,
        status=_status(live),
        reports=[
            MarkedReportResponse(
                **dict(ReportResponse.model_validate(report)), private_mark=marks.get(report.id)
            )
            for report in item.reports
        ],
        reservation=ItemReservationResponse.model_validate(live) if live else None,
        past_reservations=[
            ItemReservationResponse.model_validate(reservation)
            for reservation in reservations
            if reservation is not live
        ],
        matches=await find_matches(session, item.reports, live.case_id if live else None),
    )


async def private_marks(
    session: AsyncSession, item_id: uuid.UUID, operator_id: uuid.UUID
) -> dict[uuid.UUID, str | None]:
    marks = func.get_private_marks(item_id, operator_id).table_valued("report_id", "private_mark")
    rows = await session.execute(select(marks.c.report_id, marks.c.private_mark))
    return {row.report_id: row.private_mark for row in rows}


async def _reservations_of(session: AsyncSession, item_id: uuid.UUID) -> Sequence[Reservation]:
    same_object = select(FoundItem.id).where(
        or_(FoundItem.id == item_id, FoundItem.merged_into_id == item_id)
    )
    reservations = await session.scalars(
        select(Reservation)
        .where(Reservation.item_id.in_(same_object))
        .options(*_PEOPLE)
        .order_by(Reservation.reserved_at.desc(), Reservation.id.desc())
        .execution_options(populate_existing=True)
    )
    return reservations.all()


def _summarize(item: FoundItem) -> ItemSummaryResponse:
    live = _live(item.reservations)
    return ItemSummaryResponse(
        id=item.id,
        version=item.version,
        status=_status(live),
        reports=[ReportResponse.model_validate(report) for report in item.reports],
        reservation=ItemReservationResponse.model_validate(live) if live else None,
    )


def _live(reservations: Sequence[Reservation]) -> Reservation | None:
    return next((r for r in reservations if r.status is not ReservationStatus.CANCELLED), None)


def _status(live: Reservation | None) -> ItemStatus:
    if live is None:
        return ItemStatus.FREE
    if live.status is ReservationStatus.DELIVERED:
        return ItemStatus.DELIVERED
    return ItemStatus.RESERVED


def _has_status(status: ItemStatus) -> ColumnElement[bool]:
    items = select(Reservation.item_id)
    if status is ItemStatus.FREE:
        return FoundItem.id.not_in(items.where(Reservation.status != ReservationStatus.CANCELLED))
    if status is ItemStatus.RESERVED:
        return FoundItem.id.in_(items.where(Reservation.status == ReservationStatus.ACTIVE))
    return FoundItem.id.in_(items.where(Reservation.status == ReservationStatus.DELIVERED))


def _vehicles_like(typed: str) -> ColumnElement[uuid.UUID]:
    described = func.concat(Vehicle.plate, " ", Vehicle.model, " ", Vehicle.color)
    searchable = func.translate(described, PLATE_SOURCE, PLATE_TARGET)
    return (
        select(Vehicle.id)
        .where(func.strpos(searchable, normalize_text(typed)) > 0)
        .scalar_subquery()
    )


def _full_code(typed: str) -> str:
    code = typed.strip().upper().removeprefix("F-")
    return f"F-{int(code)}" if code.isdecimal() else typed
