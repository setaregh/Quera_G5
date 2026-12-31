"""The test database. These tests never touch the application database."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

import asyncpg
import httpx
import pytest
from alembic import command
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import URL, NullPool
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.admin_settings import AdminSettings, load_admin_settings
from app.core.background import BackgroundWork
from app.core.cli import CommandError
from app.core.config import WebSettings, load_web_settings
from app.core.passwords import hash_password
from app.db.base import Base
from app.db.engine import Database, create_database
from app.db.schema import alembic_config
from app.dependencies import Resources, provide
from app.main import create_app
from scripts.reset_dev_db import remove_everything
from tests.db.auth import PASSWORD
from tests.db.records import Records
from tests.web import browser

if TYPE_CHECKING:
    from tests.db.connections import Connect, Connection, EngineFor


# Created on the first start of the container
TEST_DATABASE = "lost_items_test"


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Mark every test in this folder, so ``pytest -m "not db"`` works without Docker."""
    for item in items:
        if Path(__file__).parent in item.path.parents:
            item.add_marker(pytest.mark.db)


@pytest.fixture(scope="session")
def web_settings() -> WebSettings:
    """The settings of a web process that uses the test database."""
    settings = load_web_settings().for_database(TEST_DATABASE)
    return settings.model_copy(update={"web_concurrency": 1, "max_web_workers": 2})


@pytest.fixture(scope="session")
def admin_settings() -> AdminSettings:
    """The settings of a command that works on the test database."""
    return load_admin_settings().for_database(TEST_DATABASE)


@pytest.fixture(scope="session")
def database_url(web_settings: WebSettings, admin_settings: AdminSettings) -> Callable[..., URL]:
    """Build the address of the test database for a role, or of another database."""
    passwords = {
        "app_user": web_settings.db_password,
        "app_migrator": admin_settings.db_migrator_password,
        "app_readonly": admin_settings.db_readonly_password,
        "postgres": admin_settings.postgres_password,
    }

    def for_role(role: str, database: str | None = None) -> URL:
        settings = admin_settings.for_database(database or TEST_DATABASE)
        return settings.url(role, passwords.get(role, SecretStr("none")))

    return for_role


@pytest.fixture
async def connect(database_url: Callable[..., URL]) -> AsyncIterator[Connect]:
    opened: list[Connection] = []

    async def open_as(role: str, database: str | None = None) -> Connection:
        url = database_url(role, database)
        encryption: Any = url.query["ssl"]
        try:
            connection: Connection = await asyncpg.connect(
                host=url.host,
                port=url.port,
                database=url.database,
                user=url.username,
                password=str(url.password),
                ssl=encryption,
                timeout=5,
            )
        except OSError:
            pytest.fail("The database is not reachable. Run: docker compose up -d --wait")
        opened.append(connection)
        return connection

    yield open_as

    for connection in opened:
        await connection.close()


@pytest.fixture
async def engine_for(database_url: Callable[..., URL]) -> AsyncIterator[EngineFor]:
    """Create SQLAlchemy engines by role name, and close them when the test ends."""
    engines: list[AsyncEngine] = []

    def create(role: str) -> AsyncEngine:
        engines.append(create_async_engine(database_url(role), poolclass=NullPool))
        return engines[-1]

    yield create

    for engine in engines:
        await engine.dispose()


@pytest.fixture(scope="session")
def migrated_database(admin_settings: AdminSettings) -> None:
    """Rebuild the test database once per run, from an empty schema."""
    url = admin_settings.migrator_url()
    try:
        asyncio.run(remove_everything(url))
    except CommandError as error:
        pytest.fail(str(error))
    command.upgrade(alembic_config(url), "head")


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


@pytest.fixture
async def database(web_settings: WebSettings) -> AsyncIterator[Database]:
    """The two connection pools of one web process."""
    database = create_database(web_settings)
    yield database
    await database.close()


@pytest.fixture
def api_app(tables: None, database: Database, web_settings: WebSettings) -> FastAPI:
    app = create_app(web_settings)
    provide(app, Resources(web_settings, database, BackgroundWork()))
    return app


@pytest.fixture
async def api_client(api_app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    async with browser(api_app) as client:
        yield client


@pytest.fixture
async def accounts(records: Records) -> None:
    hashed = await hash_password(PASSWORD)
    await records.user("passenger", username="passenger", password_hash=hashed)
    await records.user("operator", username="operator", password_hash=hashed)
    await records.user("passenger", username="inactive", password_hash=hashed, is_active=False)
