"""What a passenger sends to the chat, and what a passenger may see of a case."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import Field, StringConstraints

from app.core.schemas import RequestSchema, ResponseSchema
from app.db.enums import CaseStatus, ItemType, MessageStatus, SenderType


class NewMessage(RequestSchema):
    client_message_id: uuid.UUID = Field(
        description="Chosen by the browser, once per message. Send the same one when trying again."
    )
    content: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=4000, pattern=r"^[^\x00]*$"
        ),
    ]


class MessageResponse(ResponseSchema):
    id: uuid.UUID
    seq: int = Field(description="Position in the chat. Sort by this, not by time.")
    sender_type: SenderType
    client_message_id: uuid.UUID | None
    content: str
    status: MessageStatus
    reply_to_id: uuid.UUID | None
    created_at: datetime


class SentMessageResponse(ResponseSchema):
    message: MessageResponse
    reply: MessageResponse | None = Field(
        description="The assistant's newest answer to it. Empty once an operator is responsible."
    )


class OperatorName(ResponseSchema):
    full_name: str


class PassengerCaseResponse(ResponseSchema):
    """Never add notes, history, reasons or reservations here. They are for operators only."""

    id: uuid.UUID
    version: int
    tracking_code: str
    trip_id: uuid.UUID
    item_type: ItemType
    status: CaseStatus
    assigned_operator: OperatorName | None
    created_at: datetime


class PassengerChatResponse(PassengerCaseResponse):
    messages: list[MessageResponse]
