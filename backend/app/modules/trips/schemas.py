"""Passenger-visible trip details."""

import uuid
from datetime import datetime

from app.core.schemas import ResponseSchema


class TripResponse(ResponseSchema):
    id: uuid.UUID
    origin: str
    destination: str
    started_at: datetime
    ended_at: datetime
    case_count: int
