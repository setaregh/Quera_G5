"""Queries for passenger trip history."""

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Trip


async def list_trips(session: AsyncSession, passenger_id: uuid.UUID) -> Sequence[Trip]:
    async with session.begin():
        trips = await session.scalars(
            select(Trip)
            .where(Trip.passenger_id == passenger_id)
            .order_by(Trip.ended_at.desc(), Trip.id.desc())
        )
        return trips.all()
