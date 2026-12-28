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
from app.db.engine import Database, create_database
from app.db.enums import MessageStatus, SenderType
from app.db.rules import BUGS, CONFLICTS
from app.db.session import SessionDep
from app.main import create_app
from app.models import Case, InternalNote, Message
from tests.db.records import Records
from tests.db.test_rights import KEY_TARGETS, find_rules

if TYPE_CHECKING:
    from tests.db.conftest import Connect

PRIVATE = "my phone number is 0912"


@pytest.fixture
async def app(web_settings: WebSettings, migrated_database: None) -> AsyncIterator[FastAPI]:
    """The real application, started and stopped the way the web server does it."""
    app = create_app(web_settings)
    async with app.router.lifespan_context(app):
        yield app


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def test_health_answers(client: httpx.AsyncClient) -> None:
    answer = await client.get("/api/health")

    assert (answer.status_code, answer.json()) == (200, {"status": "ok"})


async def test_every_database_rule_has_an_answer(connect: Connect) -> None:
    """A new rule must be listed in app.db.rules, as a conflict or as a bug."""
    rules = await find_rules(await connect("app_migrator")) - KEY_TARGETS

    assert CONFLICTS.keys() | BUGS == rules
    assert CONFLICTS.keys() & BUGS == set()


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
    assert PRIVATE in str(record.exc_info[1]), "the driver no longer quotes data; simplify the log"
    line = json.loads(JsonFormatter().format(record))
    assert PRIVATE not in json.dumps(line)
    assert "constraint_name=ck_messages_human" in line["error"]


async def test_waiting_too_long_for_a_lock_can_be_tried_again(
    app: FastAPI, client: httpx.AsyncClient, records: Records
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
            async with app.state.database.background_sessions() as session, session.begin():
                (await session.get_one(Case, case)).item_type = "phone"
            raise

    async with app.router.lifespan_context(app):
        app.state.background.start(work(), "work")
        await asyncio.sleep(0)

    assert await records.value("cases", "item_type", case) == "phone"
    left_open = "SELECT count(*) FROM pg_stat_activity WHERE application_name LIKE 'lost-items%'"
    assert await records.owner.fetchval(f"{left_open} AND datname = current_database()") == 0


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


async def test_connection_is_free_as_soon_as_the_transaction_ends(database: Database) -> None:
    """The session may stay open longer, for example while an answer is sent."""
    async with database.request_sessions() as session:
        async with session.begin():
            await session.execute(text("SELECT 1"))
            assert in_use(database) == 1

        assert in_use(database) == 0


def in_use(database: Database) -> int:
    pool = database.request_engine.pool
    return int(pool.checkedout())  # type: ignore[attr-defined]


# Pools


async def hold_connection(sessions: async_sessionmaker[AsyncSession], seconds: float) -> None:
    async with sessions() as session, session.begin():
        await session.execute(text("SELECT pg_sleep(:seconds)"), {"seconds": seconds})


async def test_background_work_continues_while_requests_use_every_connection(
    database: Database,
) -> None:
    rush = [asyncio.create_task(hold_connection(database.request_sessions, 0.6)) for _ in range(20)]
    await asyncio.sleep(0.2)
    assert in_use(database) == 8

    async with asyncio.timeout(0.2):
        await hold_connection(database.background_sessions, 0)

    await asyncio.gather(*rush)


async def test_four_overloaded_workers_stay_within_forty_connections(
    connect: Connect, web_settings: WebSettings
) -> None:
    """Two old and two new workers, the most that can run during a restart."""
    workers = [create_database(web_settings) for _ in range(4)]
    postgres = await connect("postgres")
    work = [
        asyncio.create_task(hold_connection(sessions, 0.5))
        for worker in workers
        for sessions in (worker.request_sessions, worker.background_sessions)
        for _ in range(12)
    ]

    await asyncio.sleep(0.4)
    open_now = await postgres.fetchval(
        "SELECT count(*) FROM pg_stat_activity WHERE application_name LIKE 'lost-items%' "
        "AND datname = current_database()"
    )
    results = await asyncio.gather(*work, return_exceptions=True)
    for worker in workers:
        await worker.close()

    assert open_now == 40
    refused = {type(result).__name__ for result in results if result is not None}
    assert refused <= {"TimeoutError"}, "some requests waited too long, none was refused"
