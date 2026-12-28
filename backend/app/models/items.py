"""Physical items, and the driver reports that describe them.

Several reports can describe one item. After an operator confirms a duplicate, both reports point
at the surviving item and the other item is marked as merged.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    CheckConstraint,
    Computed,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Sequence,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, HasCreatedAt, HasId, HasUpdatedAt

if TYPE_CHECKING:
    from app.models.reservations import Reservation
    from app.models.trips import Vehicle
    from app.models.users import User

Sequence("report_code_seq", start=101, metadata=Base.metadata)


class FoundItem(HasId, HasCreatedAt, HasUpdatedAt, Base):
    """One physical object. Whether it is free, reserved or delivered follows from its
    reservations and is not stored."""

    __tablename__ = "found_items"
    __table_args__ = (
        # Target of the "item must not be merged" foreign keys here and on two other tables.
        UniqueConstraint("id", "is_merged", name="uq_found_items_id_is_merged"),
        CheckConstraint("merged_into_id <> id", name="not_self"),
        CheckConstraint(
            "num_nonnulls(merged_into_id, merged_at, merged_by_id) IN (0, 3)",
            name="merge_complete",
        ),
        # An item can only be merged into one that is not merged, which rules out cycles.
        ForeignKeyConstraint(
            ["merged_into_id", "target_is_merged"],
            ["found_items.id", "found_items.is_merged"],
            name="fk_found_items_target_unmerged",
        ),
        Index(None, "merged_into_id"),
        Index(None, "merged_by_id"),
    )

    merged_into_id: Mapped[uuid.UUID | None]
    merged_at: Mapped[datetime | None]
    merged_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    is_merged: Mapped[bool] = mapped_column(Computed("merged_into_id IS NOT NULL", persisted=True))
    # Always false or empty. Exists only for the foreign key above.
    target_is_merged: Mapped[bool | None] = mapped_column(
        Computed("CASE WHEN merged_into_id IS NOT NULL THEN false END", persisted=True)
    )
    version: Mapped[int] = mapped_column(server_default=text("1"))

    __mapper_args__: dict[str, Any] = {  # noqa: RUF012
        "eager_defaults": True,
        "version_id_col": version,
    }

    merged_by: Mapped[User | None] = relationship(lazy="raise")
    merged_into: Mapped[FoundItem | None] = relationship(
        primaryjoin="foreign(FoundItem.merged_into_id) == remote(FoundItem.id)",
        back_populates="merged_items",
        lazy="raise",
    )
    merged_items: Mapped[list[FoundItem]] = relationship(
        primaryjoin="FoundItem.id == remote(foreign(FoundItem.merged_into_id))",
        back_populates="merged_into",
        lazy="raise",
    )
    reports: Mapped[list[DriverReport]] = relationship(
        primaryjoin="FoundItem.id == foreign(DriverReport.item_id)",
        back_populates="item",
        order_by="DriverReport.created_at",
        lazy="raise",
    )
    reservations: Mapped[list[Reservation]] = relationship(
        primaryjoin="FoundItem.id == foreign(Reservation.item_id)",
        back_populates="item",
        order_by="Reservation.reserved_at",
        lazy="raise",
    )


class DriverReport(HasId, HasCreatedAt, HasUpdatedAt, Base):
    """What a driver said in one call, under one tracking code."""

    __tablename__ = "driver_reports"
    __table_args__ = (
        UniqueConstraint("tracking_code"),
        UniqueConstraint("created_by_id", "client_report_id", name="uq_driver_reports_client_id"),
        ForeignKeyConstraint(
            ["item_id", "item_is_merged"],
            ["found_items.id", "found_items.is_merged"],
            name="fk_driver_reports_item_unmerged",
        ),
        Index(None, "item_id"),
        Index(None, "original_item_id"),
        Index(None, "vehicle_id", "found_at"),
        Index(None, "item_type"),
    )

    tracking_code: Mapped[str] = mapped_column(
        server_default=text("'F-' || nextval('report_code_seq')")
    )
    item_id: Mapped[uuid.UUID]
    # Always false. Exists only for the foreign key above.
    item_is_merged: Mapped[bool] = mapped_column(Computed("false", persisted=True))
    # The item this report was first filed under. Never changes, even after a merge.
    original_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("found_items.id", ondelete="RESTRICT")
    )
    vehicle_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vehicles.id", ondelete="RESTRICT"))
    created_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    client_report_id: Mapped[uuid.UUID]
    item_type: Mapped[str]
    description: Mapped[str]
    found_place: Mapped[str]
    found_at: Mapped[datetime]
    # Staff only. The web role can write this column but not read it. Use get_private_marks.
    private_mark: Mapped[str | None] = mapped_column(deferred=True, deferred_raiseload=True)

    item: Mapped[FoundItem] = relationship(
        primaryjoin="foreign(DriverReport.item_id) == FoundItem.id",
        back_populates="reports",
        lazy="raise",
    )
    original_item: Mapped[FoundItem] = relationship(foreign_keys=[original_item_id], lazy="raise")
    vehicle: Mapped[Vehicle] = relationship(lazy="raise")
    created_by: Mapped[User] = relationship(lazy="raise")
