"""Real requests against a real database, and what they answer when it refuses."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.exc import InvalidRequestError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import WebSettings
from app.core.logging import JsonFormatter
from app.db.engine import (
    CONNECTIONS_PER_WORKER,
    REQUEST_POOL_OVERFLOW,
    REQUEST_POOL_SIZE,
    Database,
    create_database,
)
from app.db.enums import MessageStatus, SenderType
from app.db.rules import CONFLICTS
from app.dependencies import Resources, SessionDep
from app.main import create_app
from app.models import Case, InternalNote, Message
from tests.db.catalog import find_rules
from tests.db.connections import eventually, open_connections
from tests.db.records import Records
from tests.web import running

if TYPE_CHECKING:
    from tests.db.connections import Connect

PRIVATE = "my phone number is 0912"

# These depend only on values that the code chooses itself, or that PostgreSQL generates.
ONLY_A_BUG_BREAKS = {
    "fk_case_events_reservation_same_case",
    "fk_messages_event_same_case",
    "fk_messages_reply_same_case",
    "fk_summaries_message_same_case",
    "tr_messages_reply_starts_streaming",
    "tr_messages_text_only_grows",
    "tr_model_runs_live_lease_is_kept",
    "uq_cases_tracking_code",
    "uq_driver_reports_tracking_code",
    "uq_messages_case_seq",
    "uq_messages_event",
    "uq_model_runs_fencing_token",
    "uq_model_runs_message",
    "uq_model_runs_summary",
}


@pytest.fixture
def app(web_settings: WebSettings, migrated_database: None) -> FastAPI:
    return create_app(web_settings)


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    async with running(app) as client:
        yield client


async def test_health_answers(client: httpx.AsyncClient) -> None:
    answer = await client.get("/api/health")

    assert (answer.status_code, answer.json()) == (200, {"status": "ok"})


async def test_every_rule_that_a_race_can_break_has_an_answer(connect: Connect) -> None:
    """A check constraint looks only at its own row, so only a bug can break it. For any other new
    rule, decide whether two requests at the same moment can break it."""
    rules = await find_rules(await connect("app_migrator"))
    undecided = {rule for rule in rules if not rule.startswith("ck_")} - ONLY_A_BUG_BREAKS

    assert undecided == CONFLICTS.keys()


async def test_repeated_request_is_a_conflict(
    app: FastAPI, client: httpx.AsyncClient, records: Records
) -> None:
    case, author, request_id = await records.case(), await records.user(), uuid.uuid4()

    @app.post("/note")
    async def add_note(session: SessionDep) -> None:
        async with session.begin():
            session.add(
                InternalNote(
                    case_id=case, author_id=author, client_note_id=request_id, content=PRIVATE
                )
            )

    first, second = await client.post("/note"), await client.post("/note")

    assert first.status_code == 200
    assert (second.status_code, second.json()["error"]["code"]) == (409, "duplicate_request")
    assert PRIVATE not in second.text


async def test_broken_internal_rule_is_our_bug_and_keeps_the_data_private(
    app: FastAPI,
    client: httpx.AsyncClient,
    records: Records,
    caplog: pytest.LogCaptureFixture,
) -> None:
    case = await records.case()

    @app.post("/message")
    async def add_message(session: SessionDep) -> None:
        async with session.begin():
            message = Message(
                case_id=case,
                seq=1,
                sender_type=SenderType.PASSENGER,
                content=PRIVATE,
                status=MessageStatus.COMPLETE,
            )
            session.add(message)

    answer = await client.post("/message")

    assert (answer.status_code, answer.json()["error"]["code"]) == (500, "internal_error")
    assert PRIVATE not in answer.text
    (record,) = [record for record in caplog.records if record.levelno == logging.ERROR]
    assert record.exc_info
    line = json.loads(JsonFormatter().format(record))
    assert PRIVATE not in json.dumps(line)
    assert "constraint_name=ck_messages_human" in line["error"]


async def test_waiting_too_long_for_a_lock_can_be_tried_again(
    app: FastAPI, client: httpx.AsyncClient, records: Records, caplog: pytest.LogCaptureFixture
) -> None:
    case = await records.case()

    @app.post("/change")
    async def change(session: SessionDep) -> None:
        async with session.begin():
            await session.execute(text("SET LOCAL lock_timeout = '50ms'"))
            (await session.get_one(Case, case)).item_type = "phone"

    async with records.web.transaction():
        await records.web.execute("SELECT 1 FROM cases WHERE id = $1 FOR UPDATE", case)
        answer = await client.post("/change")

    assert (answer.status_code, answer.json()["error"]["code"]) == (503, "busy")
    assert answer.headers["Retry-After"] == "1"
    assert "LockNotAvailableError" in caplog.text


async def test_lost_connection_can_be_tried_again(
    app: FastAPI, client: httpx.AsyncClient, connect: Connect
) -> None:
    postgres = await connect("postgres")

    @app.get("/slow")
    async def slow(session: SessionDep) -> None:
        async with session.begin():
            pid = await session.scalar(text("SELECT pg_backend_pid()"))
            await postgres.execute("SELECT pg_terminate_backend($1)", pid)
            await session.execute(text("SELECT 1"))

    answer = await client.get("/slow")
    again = await client.get("/api/health")

    assert (answer.status_code, answer.json()["error"]["code"]) == (503, "database_unavailable")
    assert again.status_code == 200


async def test_background_work_can_save_before_the_database_closes(
    web_settings: WebSettings, records: Records
) -> None:
    case = await records.case()
    app = create_app(web_settings)

    async def work() -> None:
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            async with resources.database.background_sessions() as session, session.begin():
                (await session.get_one(Case, case)).item_type = "phone"
            raise

    async with running(app):
        resources: Resources = app.state.resources
        resources.background.start(work(), "work")
        await asyncio.sleep(0)

    assert await records.value("cases", "item_type", case) == "phone"
    assert await open_connections(records.owner) == 0


# Sessions


async def test_query_without_a_transaction_is_refused(database: Database) -> None:
    async with database.request_sessions() as session:
        with pytest.raises(InvalidRequestError, match="begin"):
            await session.execute(text("SELECT 1"))


async def test_error_undoes_the_whole_transaction(database: Database, records: Records) -> None:
    case = await records.case()

    async def stop_halfway(session: AsyncSession) -> None:
        async with session.begin():
            (await session.get_one(Case, case)).item_type = "phone"
            await session.flush()
            raise RuntimeError

    async with database.request_sessions() as session:
        with pytest.raises(RuntimeError):
            await stop_halfway(session)

    assert await records.value("cases", "item_type", case) == "earbuds"


# Pools


async def hold_connection(
    sessions: async_sessionmaker[AsyncSession], release: asyncio.Event
) -> None:
    async with sessions() as session, session.begin():
        await session.execute(text("SELECT 1"))
        await release.wait()


async def test_background_work_continues_while_requests_use_every_connection(
    database: Database, connect: Connect
) -> None:
    observer, release = await connect("postgres"), asyncio.Event()

    async def every_connection_is_used() -> bool:
        return await open_connections(observer) == REQUEST_POOL_SIZE + REQUEST_POOL_OVERFLOW

    rush = [
        asyncio.create_task(hold_connection(database.request_sessions, release)) for _ in range(20)
    ]
    try:
        await eventually(every_connection_is_used)
        async with asyncio.timeout(2), database.background_sessions() as session, session.begin():
            await session.execute(text("SELECT 1"))
    finally:
        release.set()
        await asyncio.gather(*rush)


async def test_overloaded_workers_open_no_more_connections_than_planned(
    connect: Connect, web_settings: WebSettings
) -> None:
    """The startup check relies on this number when it compares the workers with the role limit."""
    observer, release = await connect("postgres"), asyncio.Event()
    workers = [create_database(web_settings) for _ in range(2)]
    planned = len(workers) * CONNECTIONS_PER_WORKER

    async def every_connection_is_used() -> bool:
        return await open_connections(observer) >= planned

    work = [
        asyncio.create_task(hold_connection(sessions, release))
        for worker in workers
        for sessions in (worker.request_sessions, worker.background_sessions)
        for _ in range(12)
    ]
    try:
        await eventually(every_connection_is_used)
        await asyncio.sleep(0.2)  # time for one connection too many
        assert await open_connections(observer) == planned
    finally:
        release.set()
        await asyncio.gather(*work, return_exceptions=True)
        for worker in workers:
            await worker.close()


async def test_first_request_after_a_database_restart_works(
    client: httpx.AsyncClient, connect: Connect
) -> None:
    assert (await client.get("/api/health")).status_code == 200
    postgres = await connect("postgres")
    await postgres.execute(
        "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
        "WHERE application_name LIKE 'lost-items%' AND datname = current_database()"
    )

    assert (await client.get("/api/health")).status_code == 200
