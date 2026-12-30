"""Authenticated access to a passenger's own trips."""

from fastapi import APIRouter, Response

from app.dependencies import SessionDep
from app.modules.auth.dependencies import CurrentPassenger
from app.modules.trips import service
from app.modules.trips.schemas import TripResponse

router = APIRouter(prefix="/v1/trips", tags=["trips"])


@router.get("")
async def list_trips(
    passenger: CurrentPassenger, session: SessionDep, response: Response
) -> list[TripResponse]:
    response.headers["Cache-Control"] = "no-store"
    trips = await service.list_trips(session, passenger.id)
    return [TripResponse.model_validate(trip) for trip in trips]
