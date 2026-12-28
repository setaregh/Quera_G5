"""Everything shown in a case's chat."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, HasId, HasUpdatedAt, TextEnum, one_of, references, related
from app.db.enums import MessageStatus, SenderType

if TYPE_CHECKING:
    from app.models.assistant import ModelRun
    from app.models.cases import Case, CaseEvent
    from app.models.users import User


class Message(HasId, HasUpdatedAt, Base):
    """Fixed once saved. Only an assistant reply that is still streaming can change, and its text
    can only grow. Triggers enforce both."""

    __tablename__ = "messages"
    __table_args__ = (
        # Target of the foreign keys that keep replies and summaries inside one case.
        UniqueConstraint("id", "case_id", name="uq_messages_id_case"),
        UniqueConstraint("case_id", "seq", name="uq_messages_case_seq"),
        UniqueConstraint("sender_id", "client_message_id", name="uq_messages_client_id"),
        UniqueConstraint("event_id", name="uq_messages_event"),
        ForeignKeyConstraint(
            ["reply_to_id", "case_id"],
            ["messages.id", "messages.case_id"],
            name="fk_messages_reply_same_case",
        ),
        ForeignKeyConstraint(
            ["event_id", "case_id"],
            ["case_events.id", "case_events.case_id"],
            name="fk_messages_event_same_case",
        ),
        CheckConstraint(one_of("sender_type", SenderType), name="sender_type"),
        CheckConstraint(
            f"{one_of('status', MessageStatus)} "
            "AND (sender_type = 'assistant' OR status = 'complete')",
            name="status",
        ),
        CheckConstraint(
            "num_nonnulls(sender_id, client_message_id) = "
            "CASE WHEN sender_type IN ('passenger', 'operator') THEN 2 ELSE 0 END",
            name="human",
        ),
        CheckConstraint("sender_type <> 'assistant' OR reply_to_id IS NOT NULL", name="reply"),
        CheckConstraint("event_id IS NULL OR sender_type = 'system'", name="event"),
        Index(
            "uq_messages_one_live_reply",
            "reply_to_id",
            unique=True,
            postgresql_where=text(
                "sender_type = 'assistant' AND status IN ('streaming', 'complete')"
            ),
        ),
        Index(None, "reply_to_id"),
    )

    case_id: Mapped[uuid.UUID] = mapped_column(references("cases.id"))
    # From Case.next_message_seq
    seq: Mapped[int]
    sender_type: Mapped[SenderType] = mapped_column(TextEnum(SenderType))
    sender_id: Mapped[uuid.UUID | None] = mapped_column(references("users.id"))
    client_message_id: Mapped[uuid.UUID | None]
    content: Mapped[str]
    status: Mapped[MessageStatus] = mapped_column(TextEnum(MessageStatus))
    reply_to_id: Mapped[uuid.UUID | None]
    event_id: Mapped[uuid.UUID | None]
    created_at: Mapped[datetime] = mapped_column(
        server_default=func.clock_timestamp(), sort_order=100
    )

    case: Mapped[Case] = related(back_populates="messages")
    sender: Mapped[User | None] = related()
    reply_to: Mapped[Message | None] = related(
        primaryjoin="foreign(Message.reply_to_id) == remote(Message.id)"
    )
    event: Mapped[CaseEvent | None] = related(
        primaryjoin="foreign(Message.event_id) == CaseEvent.id"
    )
    model_run: Mapped[ModelRun | None] = related(back_populates="message")
