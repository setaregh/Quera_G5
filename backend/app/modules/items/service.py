"""Register a physical item and the report describing it together."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.db.enums import UserRole
from app.db.rules import broken_rule
from app.models import DriverReport, FoundItem, Vehicle
from app.modules.auth.service import require_session
from app.modules.auth.tokens import SessionClaims, invalid_session
from app.modules.items.schemas import (
    PLATE_SOURCE,
    PLATE_TARGET,
    RegisterReport,
    RegistrationReceipt,
    VehicleResponse,
    VehicleResults,
)


async def lookup(session: AsyncSession, query: str) -> VehicleResults:
    plate = func.translate(Vehicle.plate, PLATE_SOURCE, PLATE_TARGET)
    async with session.begin():
        rows = await session.execute(
            select(Vehicle.id, Vehicle.plate, Vehicle.model, Vehicle.color)
            .where(func.strpos(plate, query) > 0)
            .order_by((plate == query).desc(), plate, Vehicle.id)
            .limit(10)
        )
        return VehicleResults(vehicles=[VehicleResponse.model_validate(row) for row in rows])


async def _previous(
    session: AsyncSession, operator_id: uuid.UUID, body: RegisterReport
) -> RegistrationReceipt | None:
    # Compare only this report's mark, through the operator-only function. The current
    # item can change on merge, so resolve it in the same statement as the comparison.
    marks = func.get_private_marks(DriverReport.item_id, operator_id).table_valued(
        "report_id", "private_mark"
    )
    same_mark = (
        select(marks.c.report_id)
        .where(
            marks.c.report_id == DriverReport.id,
            marks.c.private_mark.is_not_distinct_from(body.private_mark),
        )
        .correlate(DriverReport)
        .exists()
    )
    row = (
        await session.execute(
            select(DriverReport, same_mark).where(
                DriverReport.created_by_id == operator_id,
                DriverReport.client_report_id == body.client_report_id,
            )
        )
    ).one_or_none()
    if row is None:
        return None
    report, mark_matches = row
    if report.updated_at > report.created_at:
        return RegistrationReceipt.model_validate(report)
    if not mark_matches or (
        report.vehicle_id,
        report.item_type,
        report.description,
        report.found_place,
        report.found_at,
    ) != (body.vehicle_id, body.item_type, body.description, body.found_place, body.found_at):
        raise ConflictError(
            "client_report_id_conflict", "This request ID was used for a different report."
        )
    return RegistrationReceipt.model_validate(report)


async def register(
    session: AsyncSession, claims: SessionClaims, body: RegisterReport
) -> RegistrationReceipt:
    async with session.begin():
        if claims.role is not UserRole.OPERATOR:
            raise invalid_session()
        await require_session(session, claims, lock_session=True)
        receipt = await _register_or_replay(session, claims.user_id, body)
        # A write may have waited on another request. Recheck account and expiry
        # at the final statement, while the session is still protected from logout.
        await require_session(session, claims)
        return receipt


async def _register_or_replay(
    session: AsyncSession, operator_id: uuid.UUID, body: RegisterReport
) -> RegistrationReceipt:
    previous = await _previous(session, operator_id, body)
    if previous is not None:
        return previous
    if await session.scalar(select(Vehicle.id).where(Vehicle.id == body.vehicle_id)) is None:
        raise NotFoundError("vehicle_not_found", "There is no such vehicle.")

    # A concurrent insert can win after our first read. Undo both inserts before
    # reading its receipt, without aborting the outer transaction.
    try:
        async with session.begin_nested():
            item = FoundItem()
            session.add(item)
            await session.flush()
            report = DriverReport(
                item_id=item.id,
                original_item_id=item.id,
                created_by_id=operator_id,
                client_report_id=body.client_report_id,
                vehicle_id=body.vehicle_id,
                item_type=body.item_type,
                description=body.description,
                found_place=body.found_place,
                found_at=body.found_at,
                private_mark=body.private_mark,
            )
            session.add(report)
            await session.flush()
            return RegistrationReceipt.model_validate(report)
    except IntegrityError as error:
        if broken_rule(error) != "uq_driver_reports_client_id":
            raise
        previous = await _previous(session, operator_id, body)
        if previous is None:
            raise
        return previous
