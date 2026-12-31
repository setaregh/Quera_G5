"""Request and response shapes for passenger case creation."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import Field, StringConstraints

from app.core.schemas import RequestSchema, ResponseSchema
from app.db.enums import CaseStatus, ItemType


class NewCase(RequestSchema):
    trip_id: uuid.UUID
    item_type: ItemType
    summary: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=4000, pattern=r"^[^\x00]*$"
        ),
    ]
    client_message_id: uuid.UUID | None = Field(
        default=None, description="Reuse this UUID when retrying the same report."
    )


class CaseResponse(ResponseSchema):
    id: uuid.UUID
    tracking_code: str
    trip_id: uuid.UUID
    item_type: ItemType
    status: CaseStatus
    created_at: datetime
