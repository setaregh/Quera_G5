"""The migrations build exactly the schema that the models describe."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from typing import TYPE_CHECKING

import pytest
from alembic import command
from alembic.script import ScriptDirectory
from sqlalchemy import URL, NullPool
from sqlalchemy.ext.asyncio import create_async_engine

from app.db.base import Base
from app.db.schema import alembic_config
from tests.db.catalog import SCHEMA, read

if TYPE_CHECKING:
    from app.core.admin_settings import AdminSettings
    from tests.db.catalog import Facts
    from tests.db.connections import Connect, Connection

COUNT_LEFTOVERS = """
    SELECT (SELECT count(*) FROM pg_class
             WHERE relnamespace = 'public'::regnamespace AND relname NOT LIKE 'alembic_version%')
         + (SELECT count(*) FROM pg_proc WHERE pronamespace = 'public'::regnamespace)
"""


async def describe(connection: Connection) -> Facts:
    """The schema without Alembic's own table, which the models do not know."""
    facts = await read(connection, SCHEMA)
    return {
        name: {row for row in rows if row[0] != "alembic_version"} for name, rows in facts.items()
    }


def test_there_is_one_latest_migration() -> None:
    """Two heads mean that two branches each added a migration. Merge them first."""
    assert len(ScriptDirectory.from_config(alembic_config()).get_heads()) == 1


@pytest.mark.usefixtures("migrated_database")
async def test_migrations_run_down_and_up_again(
    admin_settings: AdminSettings, connect: Connect
) -> None:
    owner, config = await connect("app_migrator"), alembic_config(admin_settings.migrator_url())
    before = await describe(owner)

    # Alembic starts its own event loop, so it needs a thread of its own here.
    await asyncio.to_thread(command.downgrade, config, "base")
    leftovers = await owner.fetchval(COUNT_LEFTOVERS)
    await asyncio.to_thread(command.upgrade, config, "head")

    assert leftovers == 0
    assert await describe(owner) == before


@pytest.fixture
async def built_from_models(
    database_url: Callable[..., URL], connect: Connect
) -> AsyncIterator[Connection]:
    """A second, temporary database that SQLAlchemy creates straight from the models."""
    name = "models_only_test"
    postgres = await connect("postgres")
    await postgres.execute(f"DROP DATABASE IF EXISTS {name}")
    await postgres.execute(f"CREATE DATABASE {name}")
    engine = create_async_engine(database_url("postgres", name), poolclass=NullPool)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    await engine.dispose()

    yield await connect("postgres", name)

    await postgres.execute(f"DROP DATABASE {name} WITH (FORCE)")


@pytest.mark.usefixtures("migrated_database")
async def test_models_match_the_migrated_database(
    connect: Connect, built_from_models: Connection
) -> None:
    """Alembic misses changes to checks, computed columns and defaults. This does not."""
    migrated = await describe(await connect("app_migrator"))
    modelled = await describe(built_from_models)

    for kind, facts in migrated.items():
        assert facts, f"nothing to compare: {kind}"
        assert facts - modelled[kind] == set(), f"{kind} only in the migrations"
        assert modelled[kind] - facts == set(), f"{kind} only in the models"


@pytest.mark.usefixtures("migrated_database")
async def test_every_foreign_key_has_an_index(connect: Connect) -> None:
    owner = await connect("app_migrator")

    missing = await owner.fetch(
        """
        SELECT conrelid::regclass::text AS table_name, conname
          FROM pg_constraint AS c
         WHERE contype = 'f' AND connamespace = 'public'::regnamespace
           AND NOT EXISTS (SELECT 1 FROM pg_index AS i
                            WHERE i.indrelid = c.conrelid AND i.indkey[0] = c.conkey[1]
                              AND i.indpred IS NULL)
        """
    )

    assert [tuple(row) for row in missing] == []
