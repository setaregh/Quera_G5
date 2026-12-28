"""Plain connections to the test database, and what they can observe about other ones."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Protocol

import pytest

if TYPE_CHECKING:
    import asyncpg
    from sqlalchemy.ext.asyncio import AsyncEngine

    type Connection = asyncpg.Connection[asyncpg.Record]
    type EngineFor = Callable[[str], AsyncEngine]


class Connect(Protocol):
    """Opens a connection by role name, to the test database unless another one is named."""

    def __call__(self, role: str, database: str | None = None) -> Awaitable[Connection]: ...


async def open_connections(observer: Connection) -> int:
    """How many connections the backend has open to the observer's database."""
    count: int = await observer.fetchval(
        "SELECT count(*) FROM pg_stat_activity "
        "WHERE application_name LIKE 'lost-items%' AND datname = current_database()"
    )
    return count


async def until_blocks(holder: Connection, waiting: asyncio.Task[object]) -> None:
    """Return as soon as another connection waits for a lock of ``holder``."""
    for _ in range(500):
        if await holder.fetchval(
            "SELECT count(*) FROM pg_locks "
            "WHERE NOT granted AND pg_backend_pid() = ANY(pg_blocking_pids(pid))"
        ):
            return
        if waiting.done():
            break
        await asyncio.sleep(0.01)
    pytest.fail("Nothing ever waited for the lock, so this test proves nothing.")


async def eventually(check: Callable[[], Awaitable[bool]]) -> None:
    """Wait until the check is true, however slow this computer is."""
    for _ in range(1000):
        if await check():
            return
        await asyncio.sleep(0.02)
    pytest.fail("It never happened.")
