"""A lost-item request, its permanent history and the staff notes on it."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Sequence,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, HasCreatedAt, HasId, HasUpdatedAt, TextEnum, one_of
from app.db.enums import RESERVATION_EVENTS, CaseStatus, CloseOutcome, EventType

if TYPE_CHECKING:
    from app.models.assistant import Summary
    from app.models.items import FoundItem
    from app.models.messages import Message
    from app.models.reservations import Reservation
    from app.models.trips import Trip
    from app.models.users import User

Sequence("case_code_seq", start=101, metadata=Base.metadata)


class Case(HasId, HasCreatedAt, HasUpdatedAt, Base):
    __tablename__ = "cases"
    __table_args__ = (
        UniqueConstraint("tracking_code"),
        CheckConstraint(one_of("status", CaseStatus), name="status"),
        CheckConstraint(one_of("close_outcome", CloseOutcome), name="outcome"),
        CheckConstraint(
            "CASE status WHEN 'in_progress' THEN assigned_operator_id IS NOT NULL "
            "WHEN 'closed' THEN true ELSE assigned_operator_id IS NULL END",
            name="operator",
        ),
        CheckConstraint(
            "(status = 'closed') = (closed_at IS NOT NULL) "
            "AND (status = 'closed') = (close_outcome IS NOT NULL)",
            name="closed",
        ),
        CheckConstraint(
            "close_outcome IS DISTINCT FROM 'not_delivered' OR close_reason IS NOT NULL",
            name="close_reason",
        ),
        Index(None, "trip_id"),
        Index(None, "status", "created_at"),
        Index(None, "assigned_operator_id", "status"),
    )

    tracking_code: Mapped[str] = mapped_column(
        server_default=text("'C-' || nextval('case_code_seq')")
    )
    trip_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trips.id", ondelete="RESTRICT"))
    item_type: Mapped[str]
    status: Mapped[CaseStatus] = mapped_column(
        TextEnum(CaseStatus), server_default=CaseStatus.ASSISTANT
    )
    assigned_operator_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    # SQLAlchemy raises this on every change, so a browser can recognise an outdated response.
    version: Mapped[int] = mapped_column(server_default=text("1"))
    last_message_seq: Mapped[int] = mapped_column(server_default=text("0"))
    close_outcome: Mapped[CloseOutcome | None] = mapped_column(TextEnum(CloseOutcome))
    close_reason: Mapped[str | None]
    closed_at: Mapped[datetime | None]

    __mapper_args__: dict[str, Any] = {  # noqa: RUF012
        "eager_defaults": True,
        "version_id_col": version,
    }

    trip: Mapped[Trip] = relationship(back_populates="cases", lazy="raise")
    assigned_operator: Mapped[User | None] = relationship(lazy="raise")
    messages: Mapped[list[Message]] = relationship(
        back_populates="case", order_by="Message.seq", lazy="raise"
    )
    notes: Mapped[list[InternalNote]] = relationship(
        back_populates="case", order_by="InternalNote.created_at", lazy="raise"
    )
    events: Mapped[list[CaseEvent]] = relationship(
        back_populates="case", order_by="(CaseEvent.created_at, CaseEvent.id)", lazy="raise"
    )
    reservations: Mapped[list[Reservation]] = relationship(
        back_populates="case", order_by="Reservation.reserved_at", lazy="raise"
    )
    summaries: Mapped[list[Summary]] = relationship(
        back_populates="case", order_by="Summary.created_at", lazy="raise"
    )


class CaseEvent(HasId, Base):
    """One permanent line of history. The web role can add events but never change them."""

    __tablename__ = "case_events"
    __table_args__ = (
        UniqueConstraint("id", "case_id", name="uq_case_events_id_case"),
        # One click adds an event once, however often the browser repeats the request.
        UniqueConstraint(
            "actor_id", "client_action_id", "event_type", name="uq_case_events_action"
        ),
        ForeignKeyConstraint(
            ["reservation_id", "case_id"],
            ["reservations.id", "reservations.case_id"],
            name="fk_case_events_reservation_same_case",
        ),
        CheckConstraint(one_of("event_type", EventType), name="type"),
        # A merge belongs to two items instead of a case.
        CheckConstraint("(event_type = 'items_merged') = (case_id IS NULL)", name="case"),
        CheckConstraint(
            "num_nonnulls(item_id, target_item_id) = "
            "CASE WHEN event_type = 'items_merged' THEN 2 ELSE 0 END",
            name="items",
        ),
        CheckConstraint(
            f"({one_of('event_type', RESERVATION_EVENTS)}) = (reservation_id IS NOT NULL)",
            name="reservation",
        ),
        CheckConstraint(
            "(event_type = 'handed_off') = (to_operator_id IS NOT NULL)", name="handoff"
        ),
        CheckConstraint(
            "event_type NOT IN ('reserved', 'reservation_cancelled') OR reason IS NOT NULL",
            name="reason",
        ),
        Index(
            "uq_case_events_once_per_reservation",
            "reservation_id",
            "event_type",
            unique=True,
            postgresql_where=text(one_of("event_type", RESERVATION_EVENTS)),
        ),
        Index(None, "case_id", "created_at"),
        Index(None, "reservation_id"),
        Index(None, "to_operator_id"),
        Index(None, "item_id"),
        Index(None, "target_item_id"),
    )

    event_type: Mapped[EventType] = mapped_column(TextEnum(EventType))
    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    client_action_id: Mapped[uuid.UUID]
    case_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cases.id", ondelete="RESTRICT"))
    reservation_id: Mapped[uuid.UUID | None]
    to_operator_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    item_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("found_items.id", ondelete="RESTRICT")
    )
    target_item_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("found_items.id", ondelete="RESTRICT")
    )
    reason: Mapped[str | None]
    # now() is when the transaction started. An event that waited for a lock needs the real time.
    created_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())

    case: Mapped[Case | None] = relationship(back_populates="events", lazy="raise")
    actor: Mapped[User] = relationship(foreign_keys=[actor_id], lazy="raise")
    to_operator: Mapped[User | None] = relationship(foreign_keys=[to_operator_id], lazy="raise")
    item: Mapped[FoundItem | None] = relationship(foreign_keys=[item_id], lazy="raise")
    target_item: Mapped[FoundItem | None] = relationship(
        foreign_keys=[target_item_id], lazy="raise"
    )
    reservation: Mapped[Reservation | None] = relationship(
        primaryjoin="foreign(CaseEvent.reservation_id) == Reservation.id",
        lazy="raise",
    )


class InternalNote(HasId, HasCreatedAt, Base):
    """A staff-only note. Never send it to a passenger or to the AI provider."""

    __tablename__ = "internal_notes"
    __table_args__ = (
        UniqueConstraint("author_id", "client_note_id", name="uq_internal_notes_client_id"),
        Index(None, "case_id", "created_at"),
    )

    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cases.id", ondelete="RESTRICT"))
    author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    client_note_id: Mapped[uuid.UUID]
    content: Mapped[str]

    case: Mapped[Case] = relationship(back_populates="notes", lazy="raise")
    author: Mapped[User] = relationship(lazy="raise")
