import uuid

from fastapi import APIRouter

from app.dependencies import SessionDep
from app.modules.auth.dependencies import CurrentOperator
from app.modules.reservations import service
from app.modules.reservations.schemas import (
    CancelRequest,
    DeliverRequest,
    ReservationResponse,
    ReserveRequest,
)

router = APIRouter(prefix="/v1/cases", tags=["reservations"])


@router.post("/{case_id}/reservations", response_model=ReservationResponse, status_code=201)
async def reserve(
    case_id: uuid.UUID,
    body: ReserveRequest,
    operator: CurrentOperator,
    session: SessionDep,
) -> ReservationResponse:
    return await service.reserve(session, case_id, operator, body)


@router.post("/{case_id}/reservations/{reservation_id}/cancel", response_model=ReservationResponse)
async def cancel(
    case_id: uuid.UUID,
    reservation_id: uuid.UUID,
    body: CancelRequest,
    operator: CurrentOperator,
    session: SessionDep,
) -> ReservationResponse:
    return await service.cancel(session, case_id, reservation_id, operator, body)


@router.post("/{case_id}/reservations/{reservation_id}/deliver", response_model=ReservationResponse)
async def deliver(
    case_id: uuid.UUID,
    reservation_id: uuid.UUID,
    body: DeliverRequest,
    operator: CurrentOperator,
    session: SessionDep,
) -> ReservationResponse:
    return await service.deliver(session, case_id, reservation_id, operator, body)
