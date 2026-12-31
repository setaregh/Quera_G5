"""Operator-only endpoints for incoming driver calls."""

from typing import Annotated

from fastapi import APIRouter, Query, Response
from pydantic import AfterValidator

from app.dependencies import SessionDep
from app.modules.auth.dependencies import CurrentOperator, VerifiedClaims
from app.modules.items import service
from app.modules.items.schemas import (
    RegisterReport,
    RegistrationReceipt,
    VehicleResults,
    normalize_plate,
)

router = APIRouter(prefix="/v1", tags=["driver reports"])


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
