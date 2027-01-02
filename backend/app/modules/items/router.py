"""Operator-only endpoints for incoming driver calls and found items."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response
from pydantic import AfterValidator

from app.db.enums import ItemType
from app.dependencies import SessionDep
from app.modules.auth.dependencies import CurrentOperator, VerifiedClaims
from app.modules.items import changes, inventory, service
from app.modules.items.schemas import (
    EditReport,
    ItemDetailResponse,
    ItemStatus,
    ItemSummaryResponse,
    MergeItems,
    RegisterReport,
    RegistrationReceipt,
    VehicleResults,
    normalize_plate,
)

WITHOUT_NUL = r"^[^\x00]*$"

router = APIRouter(prefix="/v1", tags=["found items"])


@router.get("/vehicles")
async def vehicles(
    query: Annotated[str, Query(max_length=128), AfterValidator(normalize_plate)],
    operator: CurrentOperator,
    session: SessionDep,
    response: Response,
) -> VehicleResults:
    response.headers["Cache-Control"] = "no-store"
    return await service.lookup(session, query)


@router.post("/driver-reports", status_code=201)
async def register_report(
    body: RegisterReport,
    operator: CurrentOperator,
    claims: VerifiedClaims,
    session: SessionDep,
    response: Response,
) -> RegistrationReceipt:
    response.headers["Cache-Control"] = "no-store"
    return await service.register(session, claims, body)


@router.post("/driver-reports/{report_id}/edit")
async def edit_report(
    report_id: uuid.UUID,
    body: EditReport,
    operator: CurrentOperator,
    session: SessionDep,
    response: Response,
) -> ItemDetailResponse:
    response.headers["Cache-Control"] = "no-store"
    return await changes.edit_report(session, report_id, operator.id, body)


@router.get("/items")
async def list_items(
    operator: CurrentOperator,
    session: SessionDep,
    response: Response,
    tracking_code: Annotated[
        str | None, Query(min_length=1, max_length=20, pattern=WITHOUT_NUL)
    ] = None,
    vehicle: Annotated[str | None, Query(min_length=1, max_length=128, pattern=WITHOUT_NUL)] = None,
    item_type: ItemType | None = None,
    status: ItemStatus | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
) -> list[ItemSummaryResponse]:
    items, total = await inventory.list_items(
        session,
        tracking_code=tracking_code,
        vehicle=vehicle,
        item_type=item_type,
        status=status,
        limit=limit,
        offset=offset,
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Total-Count"] = str(total)
    return items


@router.get("/items/{item_id}")
async def get_item(
    item_id: uuid.UUID, operator: CurrentOperator, session: SessionDep, response: Response
) -> ItemDetailResponse:
    response.headers["Cache-Control"] = "no-store"
    return await inventory.get_item(session, item_id, operator.id)


@router.post("/items/{item_id}/merge")
async def merge_items(
    item_id: uuid.UUID,
    body: MergeItems,
    operator: CurrentOperator,
    session: SessionDep,
    response: Response,
) -> ItemDetailResponse:
    response.headers["Cache-Control"] = "no-store"
    return await changes.merge_items(session, item_id, operator.id, body)
