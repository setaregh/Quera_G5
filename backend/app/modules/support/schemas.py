import uuid
from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import StringConstraints

from app.core.schemas import RequestSchema, ResponseSchema
from app.db.enums import (
    CaseStatus,
    CloseOutcome,
    EventType,
    ItemType,
    MessageStatus,
    ReservationStatus,
    SenderType,
)

WITHOUT_NUL = r"^[^\x00]*$"

WrittenText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=4000, pattern=WITHOUT_NUL),
]


class CaseList(StrEnum):
    WAITING = "waiting"
    MINE = "mine"
    CLOSED = "closed"


class AcceptCase(RequestSchema):
    client_action_id: uuid.UUID


class HandOffCase(RequestSchema):
    client_action_id: uuid.UUID
    to_operator_id: uuid.UUID


class CloseCase(RequestSchema):
    client_action_id: uuid.UUID
    reason: WrittenText


class NewNote(RequestSchema):
    client_note_id: uuid.UUID
    content: WrittenText


class NewReply(RequestSchema):
    client_message_id: uuid.UUID
    content: WrittenText


class PersonResponse(ResponseSchema):
    id: uuid.UUID
    full_name: str


class VehicleResponse(ResponseSchema):
    id: uuid.UUID
    plate: str
    model: str
    color: str
    driver_name: str


class CaseTripResponse(ResponseSchema):
    id: uuid.UUID
    origin: str
    destination: str
    started_at: datetime
    ended_at: datetime
    passenger: PersonResponse
    vehicle: VehicleResponse


class CaseSummaryResponse(ResponseSchema):
    id: uuid.UUID
    version: int
    tracking_code: str
    item_type: ItemType
    status: CaseStatus
    assigned_operator: PersonResponse | None
    trip: CaseTripResponse
    created_at: datetime
    updated_at: datetime
    closed_at: datetime | None


class ChatMessageResponse(ResponseSchema):
    id: uuid.UUID
    seq: int
    sender_type: SenderType
    sender: PersonResponse | None
    content: str
    status: MessageStatus
    reply_to_id: uuid.UUID | None
    created_at: datetime


class NoteResponse(ResponseSchema):
    id: uuid.UUID
    author: PersonResponse
    content: str
    created_at: datetime


class CaseEventResponse(ResponseSchema):
    id: uuid.UUID
    event_type: EventType
    actor: PersonResponse
    to_operator: PersonResponse | None
    reservation_id: uuid.UUID | None
    reason: str | None
    created_at: datetime


class ReservedReportResponse(ResponseSchema):
    tracking_code: str
    item_type: ItemType
    description: str


class ReservedItemResponse(ResponseSchema):
    id: uuid.UUID
    reports: list[ReservedReportResponse]


class CaseReservationResponse(ResponseSchema):
    id: uuid.UUID
    status: ReservationStatus
    item: ReservedItemResponse
    reserve_reason: str
    reserved_by: PersonResponse
    reserved_at: datetime


class CaseDetailResponse(CaseSummaryResponse):
    close_outcome: CloseOutcome | None
    close_reason: str | None
    messages: list[ChatMessageResponse]
    notes: list[NoteResponse]
    events: list[CaseEventResponse]
    reservations: list[CaseReservationResponse]
