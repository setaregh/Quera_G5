"""The real application plus a stand-in for the AI worker. Only ``test_shutdown.py`` starts it."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from datetime import timedelta

from fastapi import FastAPI
from fastapi.responses import StreamingResponse

from app.core.background import BackgroundDep
from app.db import leases
from app.db.engine import Database
from app.db.enums import MessageStatus, RunEndReason, RunStatus
from app.db.leases import RunOwner, end_run, new_lease, owned_run
from app.db.session import DatabaseDep
from app.main import create_app
from app.models import Message, ModelRun


async def write_reply(database: Database, owner: RunOwner, reply: uuid.UUID) -> None:
    """Writes until it is cancelled. The real worker belongs to the chat module."""
    try:
        while True:
            async with database.background_sessions() as session, owned_run(session, owner):
                (await session.get_one(Message, reply)).content += "word "
            await asyncio.sleep(0.02)
    except asyncio.CancelledError:
        async with database.background_sessions() as session, owned_run(session, owner) as run:
            (await session.get_one(Message, reply)).status = MessageStatus.INTERRUPTED
            end_run(run, RunStatus.CANCELLED, RunEndReason.SHUTDOWN)
        raise


def build() -> FastAPI:
    leases.LEASE = timedelta(seconds=1)  # so that the test does not wait for 15 seconds
    app = create_app()

    @app.post("/replies/{reply}")
    async def start(reply: uuid.UUID, database: DatabaseDep, background: BackgroundDep) -> None:
        async with database.request_sessions() as session, session.begin():
            run = ModelRun(
                message_id=reply, worker_id=background.worker_id, lease_expires_at=new_lease()
            )
            session.add(run)
            await session.flush()
            owner = RunOwner.of(run)
        background.start(write_reply(database, owner, reply), f"reply {reply}")

    @app.get("/endless")
    async def endless() -> StreamingResponse:
        async def pieces() -> AsyncIterator[str]:
            while True:
                yield "still here\n"
                await asyncio.sleep(0.05)

        return StreamingResponse(pieces())

    return app
