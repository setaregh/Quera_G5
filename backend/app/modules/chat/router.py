"""The passenger's chat. Operators use the support routes instead."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Response, status
from fastapi.responses import StreamingResponse

from app.dependencies import BackgroundDep, DatabaseDep, ModelDep, SessionDep
from app.modules.auth.dependencies import CurrentPassenger
from app.modules.chat import service
from app.modules.chat.events import already_received, follow_reply
from app.modules.chat.schemas import (
    NewMessage,
    PassengerCaseResponse,
    PassengerChatResponse,
    SentMessageResponse,
)
from app.modules.chat.worker import write_reply


def _never_cache(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/v1/cases", tags=["chat"], dependencies=[Depends(_never_cache)])


@router.get("")
async def list_cases(
    passenger: CurrentPassenger,
    session: SessionDep,
    trip_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
) -> list[PassengerCaseResponse]:
    cases = await service.list_cases(
        session, passenger.id, trip_id=trip_id, limit=limit, offset=offset
    )
    return [PassengerCaseResponse.model_validate(case) for case in cases]


@router.get("/{case_id}")
async def get_chat(
    case_id: uuid.UUID, passenger: CurrentPassenger, session: SessionDep
) -> PassengerChatResponse:
    """The case and its whole chat, oldest message first."""
    return PassengerChatResponse.model_validate(
        await service.get_chat(session, case_id, passenger.id)
    )


@router.post("/{case_id}/messages", status_code=status.HTTP_201_CREATED)
async def send_message(
    case_id: uuid.UUID,
    new: NewMessage,
    passenger: CurrentPassenger,
    session: SessionDep,
    database: DatabaseDep,
    background: BackgroundDep,
    model: ModelDep,
) -> SentMessageResponse:
    """Save a message. The assistant answers it, unless an operator was asked for."""
    sent = await service.send_message(session, case_id, passenger.id, new)
    if sent.job is not None:
        background.start(write_reply(database, model, sent.job), f"reply {sent.job.reply_id}")
    return SentMessageResponse.model_validate(sent)


@router.post("/{case_id}/reply")
async def request_reply(
    case_id: uuid.UUID,
    passenger: CurrentPassenger,
    session: SessionDep,
    database: DatabaseDep,
    background: BackgroundDep,
    model: ModelDep,
) -> SentMessageResponse:
    """Answer the last message: the first one of a new case, or again after a failed reply."""
    sent = await service.request_reply(session, case_id, passenger.id)
    if sent.job is not None:
        background.start(write_reply(database, model, sent.job), f"reply {sent.job.reply_id}")
    return SentMessageResponse.model_validate(sent)


@router.post("/{case_id}/stop")
async def stop_reply(
    case_id: uuid.UUID, passenger: CurrentPassenger, session: SessionDep
) -> PassengerChatResponse:
    """Stop the reply that is being written. Does nothing if there is none."""
    return PassengerChatResponse.model_validate(
        await service.stop_reply(session, case_id, passenger.id)
    )


@router.get("/{case_id}/replies/{reply_id}/stream", response_class=StreamingResponse)
async def stream_reply(
    case_id: uuid.UUID,
    reply_id: uuid.UUID,
    passenger: CurrentPassenger,
    session: SessionDep,
    database: DatabaseDep,
    last_event_id: Annotated[str | None, Header()] = None,
) -> StreamingResponse:
    """Follow a reply with SSE. Send the last event ID again to continue after a lost connection.

    The session holds no connection while the answer is sent, because its transactions are short.
    """
    await service.check_reply(session, case_id, reply_id, passenger.id)
    return StreamingResponse(
        follow_reply(database, reply_id, already_received(last_event_id, reply_id)),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
