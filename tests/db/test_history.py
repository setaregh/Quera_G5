"""An event and the message that announces it are saved together."""

from __future__ import annotations

import uuid

import pytest

from app.db.engine import Database
from app.db.enums import EventType
from app.db.history import record_event
from app.db.locks import lock_case
from app.models import CaseEvent
from tests.db.records import Records


@pytest.mark.parametrize("text", ["Your case is closed.", None])
async def test_passenger_is_told_exactly_what_the_service_decided(
    database: Database, records: Records, text: str | None
) -> None:
    case_id, operator = await records.case(), await records.user()

    async with database.request_sessions() as session, session.begin():
        event = CaseEvent(
            event_type=EventType.CLOSED,
            actor_id=operator,
            client_action_id=uuid.uuid4(),
            reason="Only staff may see this",
        )
        await record_event(session, await lock_case(session, case_id), event, tell_passenger=text)

    assert await records.value("case_events", "case_id", event.id) == case_id
    messages = await records.web.fetch("SELECT sender_type, content, event_id, seq FROM messages")
    told = [("system", text, event.id, 1)] if text else []
    assert [tuple(message) for message in messages] == told
    assert await records.value("cases", "last_message_seq", case_id) == len(told)
