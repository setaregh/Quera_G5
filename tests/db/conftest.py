"""Connections to the test database. These tests never touch the application database."""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from typing import TYPE_CHECKING

import asyncpg
import pytest

from app.core.admin_settings import load_admin_settings
from app.core.config import load_web_settings

if TYPE_CHECKING:
    Connection = asyncpg.Connection[asyncpg.Record]
    Connect = Callable[[str], Awaitable[Connection]]

START_HINT = "The test database is not reachable. Start it with: docker compose up -d --wait"


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Mark every test in this folder, so ``pytest -m "not db"`` works without Docker."""
    for item in items:
        if Path(__file__).parent in item.path.parents:
            item.add_marker(pytest.mark.db)


@pytest.fixture(scope="session")
def role_passwords() -> dict[str, str]:
    web, admin = load_web_settings(), load_admin_settings()
    return {
        "app_user": web.db_password.get_secret_value(),
        "app_migrator": admin.db_migrator_password.get_secret_value(),
        "app_readonly": admin.db_readonly_password.get_secret_value(),
        "postgres": admin.postgres_password.get_secret_value(),
    }


@pytest.fixture
async def connect(role_passwords: dict[str, str]) -> AsyncIterator[Connect]:
    """Open connections by role name, and close them when the test ends."""
    location = load_web_settings()
    opened: list[Connection] = []

    async def open_as(role: str) -> Connection:
        try:
            connection = await asyncpg.connect(
                host=location.db_host,
                port=location.db_port,
                database=f"{location.db_name}_test",
                user=role,
                password=role_passwords.get(role, "no-password"),
                timeout=5,
            )
        except OSError:
            pytest.fail(START_HINT)
        opened.append(connection)
        return connection

    yield open_as

    for connection in opened:
        await connection.close()
