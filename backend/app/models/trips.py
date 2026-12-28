"""Rides, and the vehicles they used."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, HasCreatedAt, HasId, HasUpdatedAt, references, related

if TYPE_CHECKING:
    from app.models.cases import Case
    from app.models.users import User


class Vehicle(HasId, HasCreatedAt, HasUpdatedAt, Base):
    __tablename__ = "vehicles"
    __table_args__ = (UniqueConstraint("plate"),)

    plate: Mapped[str]
    model: Mapped[str]
    color: Mapped[str]
    driver_name: Mapped[str]


class Trip(HasId, HasCreatedAt, Base):
    __tablename__ = "trips"
    __table_args__ = (
        CheckConstraint("ended_at > started_at", name="time_order"),
        Index(None, "passenger_id", "ended_at"),
        Index(None, "vehicle_id", "ended_at"),
    )

    passenger_id: Mapped[uuid.UUID] = mapped_column(references("users.id"))
    vehicle_id: Mapped[uuid.UUID] = mapped_column(references("vehicles.id"))
    origin: Mapped[str]
    destination: Mapped[str]
    started_at: Mapped[datetime]
    ended_at: Mapped[datetime]

    passenger: Mapped[User] = related()
    vehicle: Mapped[Vehicle] = related()
    cases: Mapped[list[Case]] = related(back_populates="trip")
