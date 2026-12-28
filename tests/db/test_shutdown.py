"""Stops and kills a real server in the middle of a reply."""

from __future__ import annotations

import asyncio
import os
import signal
import socket
import sys
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from typing import TYPE_CHECKING

import httpx
import pytest

from app.core.config import PROJECT_ROOT
from tests.db.records import Records

if TYPE_CHECKING:
    from app.core.config import WebSettings

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="Windows has no such signals")

OPEN_CONNECTIONS = """
    SELECT count(*) FROM pg_stat_activity
     WHERE application_name LIKE 'lost-items%' AND datname = current_database()
"""

Process = asyncio.subprocess.Process
StartServer = Callable[[], Awaitable[tuple[Process, httpx.AsyncClient]]]


def read(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


@pytest.fixture
async def start_server(web_settings: WebSettings, tmp_path: Path) -> AsyncIterator[StartServer]:
    processes: list[Process] = []
    clients: list[httpx.AsyncClient] = []

    async def start() -> tuple[Process, httpx.AsyncClient]:
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            port = free.getsockname()[1]
        log = (tmp_path / f"server{len(processes)}.log").open("wb")
        process = await asyncio.create_subprocess_exec(
            *(sys.executable, "-m", "uvicorn", "--factory", "tests.db.shutdown_app:build"),
            *("--port", str(port), "--timeout-graceful-shutdown", "1"),
            cwd=PROJECT_ROOT,
            env={**os.environ, "DB_NAME": web_settings.db_name},
            stdout=log,
            stderr=log,
        )
        log.close()
        processes.append(process)
        client = httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}")
        clients.append(client)
        for _ in range(200):
            try:
                if (await client.get("/api/health")).status_code == 200:
                    return process, client
            except httpx.ConnectError:
                await asyncio.sleep(0.05)
        pytest.fail(f"The server did not start:\n{read(log.name)}")

    yield start

    for client in clients:
        await client.aclose()
    for process in processes:
        if process.returncode is None:
            process.kill()
            await process.wait()


async def test_stopped_server_closes_its_replies(
    start_server: StartServer, records: Records
) -> None:
    server, client = await start_server()
    reply = await records.reply(await records.case())
    (await client.post(f"/replies/{reply}")).raise_for_status()

    async with client.stream("GET", "/endless") as stream:
        assert (await anext(stream.aiter_text())).startswith("still here")
        server.send_signal(signal.SIGTERM)
        async with asyncio.timeout(5):  # one second for open answers, then the cleanup
            await server.wait()

    assert await records.value("messages", "status", reply) == "interrupted"
    assert str(await records.value("messages", "content", reply)).startswith("word word ")
    run = await records.web.fetchrow("SELECT status, end_reason FROM model_runs")
    assert run is not None
    assert tuple(run) == ("cancelled", "shutdown")
    assert await records.owner.fetchval(OPEN_CONNECTIONS) == 0


async def test_next_server_ends_the_replies_of_a_killed_one(
    start_server: StartServer, records: Records
) -> None:
    server, client = await start_server()
    reply = await records.reply(await records.case())
    (await client.post(f"/replies/{reply}")).raise_for_status()
    await asyncio.sleep(0.1)
    server.kill()
    await server.wait()
    text = await records.value("messages", "content", reply)
    assert await records.value("messages", "status", reply) == "streaming"

    await asyncio.sleep(1.1)  # the lease runs out
    await start_server()
    for _ in range(100):
        if await records.value("messages", "status", reply) != "streaming":
            break
        await asyncio.sleep(0.02)

    assert await records.value("messages", "status", reply) == "interrupted"
    assert await records.value("messages", "content", reply) == text
    run = await records.web.fetchrow("SELECT status, end_reason FROM model_runs")
    assert run is not None
    assert tuple(run) == ("abandoned", "lease_expired")
