"""Queries for passenger trip history."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Case, Trip
from app.modules.trips.schemas import TripResponse


async def list_trips(session: AsyncSession, passenger_id: uuid.UUID) -> list[TripResponse]:
    async with session.begin():
        trips = await session.execute(
            select(
                Trip.id,
                Trip.origin,
                Trip.destination,
                Trip.started_at,
                Trip.ended_at,
                func.count(Case.id).label("case_count"),
            )
            .outerjoin(Case, Case.trip_id == Trip.id)
            .where(Trip.passenger_id == passenger_id)
            .group_by(Trip.id)
            .order_by(Trip.ended_at.desc(), Trip.id.desc())
        )
        return [TripResponse.model_validate(trip) for trip in trips]
