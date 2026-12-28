"""Connections to the test database. These tests never touch the application database."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from typing import TYPE_CHECKING

import asyncpg
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import URL, NullPool
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.admin_settings import AdminSettings, load_admin_settings
from app.core.config import PROJECT_ROOT, WebSettings, load_web_settings
from app.db.base import Base
from app.db.engine import Database, create_database
from scripts.reset_dev_db import ResetRefusedError, remove_everything
from tests.db.records import Records

if TYPE_CHECKING:
    Connection = asyncpg.Connection[asyncpg.Record]
    Connect = Callable[[str], Awaitable[Connection]]
    EngineFor = Callable[[str], AsyncEngine]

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


@pytest.fixture(scope="session")
def database_url(role_passwords: dict[str, str]) -> Callable[[str], URL]:
    """Build the address of the test database for a role."""
    location = load_web_settings()

    def for_role(role: str) -> URL:
        return URL.create(
            "postgresql+asyncpg",
            username=role,
            password=role_passwords.get(role, "no-password"),
            host=location.db_host,
            port=location.db_port,
            database=f"{location.db_name}_test",
        )

    return for_role


@pytest.fixture
async def connect(database_url: Callable[[str], URL]) -> AsyncIterator[Connect]:
    """Open plain connections by role name, and close them when the test ends."""
    opened: list[Connection] = []

    async def open_as(role: str) -> Connection:
        url = database_url(role)
        try:
            connection = await asyncpg.connect(
                host=url.host,
                port=url.port,
                database=url.database,
                user=url.username,
                password=str(url.password),
                timeout=5,
            )
        except OSError:
            pytest.fail(START_HINT)
        opened.append(connection)
        return connection

    yield open_as

    for connection in opened:
        await connection.close()


@pytest.fixture
async def engine_for(database_url: Callable[[str], URL]) -> AsyncIterator[EngineFor]:
    """Create SQLAlchemy engines by role name, and close them when the test ends."""
    engines: list[AsyncEngine] = []

    def create(role: str) -> AsyncEngine:
        engines.append(create_async_engine(database_url(role), poolclass=NullPool))
        return engines[-1]

    yield create

    for engine in engines:
        await engine.dispose()


@pytest.fixture(scope="session")
def alembic_config(database_url: Callable[[str], URL]) -> Config:
    config = Config(PROJECT_ROOT / "alembic.ini")
    config.attributes["database_name"] = database_url("app_migrator").database
    return config


@pytest.fixture(scope="session")
def migrated_database(alembic_config: Config, database_url: Callable[[str], URL]) -> None:
    """Rebuild the test database once per run, from an empty schema."""
    try:
        asyncio.run(remove_everything(database_url("app_migrator")))
    except ResetRefusedError as error:
        pytest.fail(str(error))
    command.upgrade(alembic_config, "head")


@pytest.fixture
async def tables(migrated_database: None, connect: Connect) -> AsyncIterator[None]:
    """Give the test empty tables, and empty them again afterwards."""
    yield
    names = ", ".join(table.name for table in Base.metadata.sorted_tables)
    owner = await connect("app_migrator")
    await owner.execute(f"TRUNCATE {names}")


@pytest.fixture
async def records(tables: None, connect: Connect) -> Records:
    return Records(web=await connect("app_user"), owner=await connect("app_migrator"))


@pytest.fixture(scope="session")
def web_settings(database_url: Callable[[str], URL]) -> WebSettings:
    """The settings of a web process that uses the test database."""
    return load_web_settings().model_copy(update={"db_name": database_url("app_user").database})


@pytest.fixture(scope="session")
def admin_settings(database_url: Callable[[str], URL]) -> AdminSettings:
    """The settings of a script that works on the test database."""
    return load_admin_settings().model_copy(update={"db_name": database_url("postgres").database})


@pytest.fixture
async def database(web_settings: WebSettings) -> AsyncIterator[Database]:
    """The two connection pools of one web process."""
    database = create_database(web_settings)
    yield database
    await database.close()
