"""Sends a saved reply to the browser as server-sent events (SSE).

It only reads what the worker has saved. Any web process can therefore serve any reply, and a
browser that lost its connection continues where it stopped.
"""

import asyncio
import json
import uuid
from collections.abc import AsyncIterator

from sqlalchemy import select

from app.db.engine import Database
from app.db.enums import MessageStatus
from app.db.rules import DATABASE_ERRORS
from app.models import Message

LOOK_EVERY_SECONDS = 0.25
SIGN_OF_LIFE_SECONDS = 10


def already_received(last_event_id: str | None, reply_id: uuid.UUID) -> int:
    """How many characters of this reply the browser has, from ``<reply id>:<number>``."""
    reply, _, number = (last_event_id or "").partition(":")
    if reply != str(reply_id) or not (number.isascii() and number.isdecimal()):
        return 0
    return int(number[:9])


async def follow_reply(database: Database, reply_id: uuid.UUID, sent: int) -> AsyncIterator[str]:
    """``delta`` for new text, then one ``done`` with the final status."""
    silent_for = 0.0
    while True:
        try:
            # A short session for each look, so that a slow model holds no connection.
            async with database.request_sessions() as session, session.begin():
                text, status = (
                    await session.execute(
                        select(Message.content, Message.status).where(Message.id == reply_id)
                    )
                ).one()
        except DATABASE_ERRORS:
            yield _event("error", {"code": "busy"})
            return
        if len(text) > sent:
            piece, sent, silent_for = text[sent:], len(text), 0.0
            yield _event("delta", {"content": piece}, f"{reply_id}:{sent}")
        if status is not MessageStatus.STREAMING:
            yield _event("done", {"status": status})
            return
        await asyncio.sleep(LOOK_EVERY_SECONDS)
        silent_for += LOOK_EVERY_SECONDS
        if silent_for >= SIGN_OF_LIFE_SECONDS:
            silent_for = 0.0
            yield ": still here\n\n"


def _event(name: str, data: dict[str, str], event_id: str | None = None) -> str:
    # JSON puts line breaks into one line, which an event needs.
    lines = [f"event: {name}", f"data: {json.dumps(data, ensure_ascii=False)}"]
    if event_id is not None:
        lines.insert(0, f"id: {event_id}")
    return "\n".join(lines) + "\n\n"
