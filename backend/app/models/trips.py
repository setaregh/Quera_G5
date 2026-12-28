"""Rides, and the vehicles they used."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, HasCreatedAt, HasId, HasUpdatedAt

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

    passenger_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    vehicle_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vehicles.id", ondelete="RESTRICT"))
    origin: Mapped[str]
    destination: Mapped[str]
    started_at: Mapped[datetime]
    ended_at: Mapped[datetime]

    passenger: Mapped[User] = relationship(lazy="raise")
    vehicle: Mapped[Vehicle] = relationship(lazy="raise")
    cases: Mapped[list[Case]] = relationship(back_populates="trip", lazy="raise")
