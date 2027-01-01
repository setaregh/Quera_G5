"""Summaries as operators see them. Never send one to a passenger."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import StringConstraints

from app.core.schemas import RequestSchema, ResponseSchema
from app.db.enums import SummaryStatus


def _text(min_length: int) -> StringConstraints:
    return StringConstraints(
        strip_whitespace=True, min_length=min_length, max_length=4000, pattern=r"^[^\x00]*$"
    )


class ApproveSummary(RequestSchema):
    """The text as the operator wants it, edited or not."""

    item_details: Annotated[str, _text(1)]
    open_points: Annotated[str, _text(0)]
    next_question: Annotated[str, _text(0)]


class Reviewer(ResponseSchema):
    id: uuid.UUID
    full_name: str


class SummaryVersion(ResponseSchema):
    id: uuid.UUID
    status: SummaryStatus
    is_outdated: bool
    item_details: str | None
    open_points: str | None
    next_question: str | None
    last_message_id: uuid.UUID
    reviewed_by: Reviewer | None
    reviewed_at: datetime | None
    created_at: datetime


class SummaryResponse(SummaryVersion):
    last_approved: SummaryVersion | None
