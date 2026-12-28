"""AI summaries for staff, and a record of every call to the AI provider."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    Sequence,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import (
    Base,
    HasCreatedAt,
    HasId,
    HasUpdatedAt,
    HasVersion,
    TextEnum,
    one_of,
    references,
    related,
)
from app.db.enums import RunEndReason, RunStatus, SummaryStatus

if TYPE_CHECKING:
    from app.models.cases import Case
    from app.models.messages import Message
    from app.models.users import User

Sequence("model_run_fence_seq", metadata=Base.metadata)


class Summary(HasId, HasVersion, HasCreatedAt, HasUpdatedAt, Base):
    """Outdated once the passenger has written after ``last_message_id``. That is not stored."""

    __tablename__ = "summaries"
    __table_args__ = (
        ForeignKeyConstraint(
            ["last_message_id", "case_id"],
            ["messages.id", "messages.case_id"],
            name="fk_summaries_message_same_case",
        ),
        CheckConstraint(one_of("status", SummaryStatus), name="status"),
        CheckConstraint(
            "status IN ('generating', 'failed') "
            "OR num_nonnulls(item_details, open_points, next_question) = 3",
            name="text",
        ),
        CheckConstraint(
            "num_nonnulls(reviewed_by_id, reviewed_at) = "
            "CASE WHEN status IN ('approved', 'rejected') THEN 2 ELSE 0 END",
            name="review",
        ),
        Index(None, "case_id", "created_at"),
        Index(None, "last_message_id"),
        Index(None, "reviewed_by_id"),
    )

    case_id: Mapped[uuid.UUID] = mapped_column(references("cases.id"))
    last_message_id: Mapped[uuid.UUID]
    status: Mapped[SummaryStatus] = mapped_column(
        TextEnum(SummaryStatus), server_default=SummaryStatus.GENERATING
    )
    item_details: Mapped[str | None]
    open_points: Mapped[str | None]
    next_question: Mapped[str | None]
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(references("users.id"))
    reviewed_at: Mapped[datetime | None]

    case: Mapped[Case] = related(back_populates="summaries")
    last_message: Mapped[Message] = related(
        primaryjoin="foreign(Summary.last_message_id) == Message.id"
    )
    reviewed_by: Mapped[User | None] = related()
    model_run: Mapped[ModelRun | None] = related(back_populates="summary")


class ModelRun(HasId, HasCreatedAt, Base):
    """One call to the AI provider, for exactly one reply or one summary.

    ``worker_id`` and ``fencing_token`` identify the only worker that may write its result.
    """

    __tablename__ = "model_runs"
    __table_args__ = (
        UniqueConstraint("message_id", name="uq_model_runs_message"),
        UniqueConstraint("summary_id", name="uq_model_runs_summary"),
        UniqueConstraint("fencing_token"),
        CheckConstraint("num_nonnulls(summary_id, message_id) = 1", name="one_parent"),
        CheckConstraint(one_of("status", RunStatus), name="status"),
        CheckConstraint("(status = 'running') = (lease_expires_at IS NOT NULL)", name="lease"),
        CheckConstraint(
            "CASE status "
            "WHEN 'running' THEN end_reason IS NULL "
            "WHEN 'succeeded' THEN end_reason IS NOT DISTINCT FROM 'completed' "
            "WHEN 'failed' THEN "
            "coalesce(end_reason IN ('provider_error', 'provider_timeout'), false) "
            "WHEN 'cancelled' THEN coalesce(end_reason IN ('passenger_stopped', "
            "'operator_took_over', 'replaced_by_retry', 'shutdown'), false) "
            "WHEN 'abandoned' THEN end_reason IS NOT DISTINCT FROM 'lease_expired' END",
            name="end_reason",
        ),
        CheckConstraint(
            "least(first_token_ms, total_ms, input_tokens, output_tokens) >= 0", name="counts"
        ),
        Index(
            "ix_model_runs_expired_lease",
            "lease_expires_at",
            postgresql_where=text("status = 'running'"),
        ),
    )

    summary_id: Mapped[uuid.UUID | None] = mapped_column(references("summaries.id"))
    message_id: Mapped[uuid.UUID | None] = mapped_column(references("messages.id"))
    worker_id: Mapped[uuid.UUID]
    fencing_token: Mapped[int] = mapped_column(
        BigInteger, server_default=text("nextval('model_run_fence_seq')")
    )
    status: Mapped[RunStatus] = mapped_column(TextEnum(RunStatus), server_default=RunStatus.RUNNING)
    lease_expires_at: Mapped[datetime | None]
    end_reason: Mapped[RunEndReason | None] = mapped_column(TextEnum(RunEndReason))
    first_token_ms: Mapped[int | None]
    total_ms: Mapped[int | None]
    input_tokens: Mapped[int | None]
    output_tokens: Mapped[int | None]

    summary: Mapped[Summary | None] = related(back_populates="model_run")
    message: Mapped[Message | None] = related(back_populates="model_run")
