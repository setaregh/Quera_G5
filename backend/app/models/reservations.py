"""An item held for a case."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Computed,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, HasId, TextEnum, one_of
from app.db.enums import ReservationStatus

if TYPE_CHECKING:
    from app.models.cases import Case
    from app.models.items import FoundItem
    from app.models.users import User


class Reservation(HasId, Base):
    """A reservation is live while it is active or delivered. An item has at most one live
    reservation, and a trigger makes an ended reservation final."""

    __tablename__ = "reservations"
    __table_args__ = (
        # Target of the foreign key that keeps an event and its reservation in the same case.
        UniqueConstraint("id", "case_id", name="uq_reservations_id_case"),
        ForeignKeyConstraint(
            ["item_id", "live_item_is_merged"],
            ["found_items.id", "found_items.is_merged"],
            name="fk_reservations_live_item_unmerged",
        ),
        CheckConstraint(one_of("status", ReservationStatus), name="status"),
        CheckConstraint(
            "(status = 'active') = (ended_at IS NULL) "
            "AND (status = 'active') = (ended_by_id IS NULL)",
            name="ended",
        ),
        CheckConstraint(
            "(status = 'cancelled') = (cancel_reason IS NOT NULL)", name="cancel_reason"
        ),
        Index(
            "uq_reservations_one_live_per_item",
            "item_id",
            unique=True,
            postgresql_where=text("status <> 'cancelled'"),
        ),
        Index(None, "item_id"),
        Index(None, "case_id"),
        Index(None, "reserved_by_id"),
        Index(None, "ended_by_id"),
    )

    item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("found_items.id", ondelete="RESTRICT"))
    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cases.id", ondelete="RESTRICT"))
    status: Mapped[ReservationStatus] = mapped_column(
        TextEnum(ReservationStatus), server_default=ReservationStatus.ACTIVE
    )
    reserve_reason: Mapped[str]
    reserved_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    reserved_at: Mapped[datetime] = mapped_column(server_default=func.now())
    cancel_reason: Mapped[str | None]
    ended_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    ended_at: Mapped[datetime | None]
    # False while live, empty once cancelled. Exists only for the foreign key above.
    live_item_is_merged: Mapped[bool | None] = mapped_column(
        Computed("CASE WHEN status <> 'cancelled' THEN false END", persisted=True)
    )

    item: Mapped[FoundItem] = relationship(
        primaryjoin="foreign(Reservation.item_id) == FoundItem.id",
        back_populates="reservations",
        lazy="raise",
    )
    case: Mapped[Case] = relationship(back_populates="reservations", lazy="raise")
    reserved_by: Mapped[User] = relationship(foreign_keys=[reserved_by_id], lazy="raise")
    ended_by: Mapped[User | None] = relationship(foreign_keys=[ended_by_id], lazy="raise")
