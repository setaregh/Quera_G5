import uuid
from datetime import datetime

from pydantic import Field, field_validator

from app.core.schemas import RequestSchema, ResponseSchema
from app.db.enums import ReservationStatus


class ReserveRequest(RequestSchema):
    item_id: uuid.UUID
    reserve_reason: str = Field(min_length=1, max_length=2000)
    client_action_id: uuid.UUID
    last_seen_message_id: uuid.UUID | None = Field(
        default=None, description="The passenger's newest message on the operator's screen."
    )

    @field_validator("reserve_reason")
    @classmethod
    def reason_has_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("A reservation reason is required.")
        return value


class CancelRequest(RequestSchema):
    reason: str = Field(min_length=1, max_length=2000)
    client_action_id: uuid.UUID

    @field_validator("reason")
    @classmethod
    def reason_has_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("A cancellation reason is required.")
        return value


class DeliverRequest(RequestSchema):
    client_action_id: uuid.UUID


class ReservationResponse(ResponseSchema):
    id: uuid.UUID
    case_id: uuid.UUID
    item_id: uuid.UUID
    status: ReservationStatus
    reserve_reason: str
    reserved_by_id: uuid.UUID
    reserved_at: datetime
    cancel_reason: str | None
    ended_by_id: uuid.UUID | None
    ended_at: datetime | None
