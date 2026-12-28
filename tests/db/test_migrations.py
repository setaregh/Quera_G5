"""The migrations build exactly the schema that the models describe."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from typing import TYPE_CHECKING

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import URL, NullPool, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.db.base import Base

if TYPE_CHECKING:
    from tests.db.conftest import Connect, EngineFor

# One line of text for every column, rule, index and sequence
DESCRIBE_SCHEMA = text(
    """
    SELECT 'column ' || c.relname || '.' || a.attname || ' '
           || format_type(a.atttypid, a.atttypmod)
           || ' not null=' || a.attnotnull || ' generated=' || a.attgenerated::text
           || ' default=' || coalesce(pg_get_expr(d.adbin, d.adrelid), 'none') AS line
      FROM pg_attribute AS a
      JOIN pg_class AS c ON c.oid = a.attrelid AND c.relkind = 'r'
      LEFT JOIN pg_attrdef AS d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
     WHERE c.relnamespace = 'public'::regnamespace AND a.attnum > 0 AND NOT a.attisdropped
    UNION ALL
    SELECT 'constraint ' || conrelid::regclass || '.' || conname || ' '
           || pg_get_constraintdef(oid)
      FROM pg_constraint
     WHERE connamespace = 'public'::regnamespace AND conrelid <> 0
    UNION ALL
    SELECT 'index ' || indexdef FROM pg_indexes WHERE schemaname = 'public'
    UNION ALL
    SELECT 'sequence ' || sequencename || ' starts at ' || start_value
      FROM pg_sequences WHERE schemaname = 'public'
    """
)

COUNT_LEFTOVERS = """
    SELECT (SELECT count(*) FROM pg_class
             WHERE relnamespace = 'public'::regnamespace AND relname NOT LIKE 'alembic_version%')
         + (SELECT count(*) FROM pg_proc WHERE pronamespace = 'public'::regnamespace)
"""


async def describe(engine: AsyncEngine) -> set[str]:
    async with engine.connect() as connection:
        lines = await connection.scalars(DESCRIBE_SCHEMA)
        return {line for line in lines if "alembic_version" not in line}


def test_there_is_one_latest_migration(alembic_config: Config) -> None:
    """Two heads mean that two branches each added a migration. Merge them first."""
    assert len(ScriptDirectory.from_config(alembic_config).get_heads()) == 1


@pytest.mark.usefixtures("migrated_database")
async def test_migrations_run_down_and_up_again(
    alembic_config: Config, connect: Connect, engine_for: EngineFor
) -> None:
    engine = engine_for("app_migrator")
    before = await describe(engine)

    # Alembic starts its own event loop, so it needs a thread of its own here.
    await asyncio.to_thread(command.downgrade, alembic_config, "base")
    owner = await connect("app_migrator")
    leftovers = await owner.fetchval(COUNT_LEFTOVERS)
    await asyncio.to_thread(command.upgrade, alembic_config, "head")

    assert leftovers == 0
    assert await describe(engine) == before


@pytest.fixture
async def database_built_from_models(
    database_url: Callable[[str], URL], connect: Connect
) -> AsyncIterator[AsyncEngine]:
    """A second, temporary database that SQLAlchemy creates straight from the models."""
    postgres = await connect("postgres")
    await postgres.execute("DROP DATABASE IF EXISTS models_only_test")
    await postgres.execute("CREATE DATABASE models_only_test")
    url = database_url("postgres").set(database="models_only_test")
    engine = create_async_engine(url, poolclass=NullPool)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    yield engine

    await engine.dispose()
    await postgres.execute("DROP DATABASE models_only_test")


@pytest.mark.usefixtures("migrated_database")
async def test_models_match_the_migrated_database(
    engine_for: EngineFor, database_built_from_models: AsyncEngine
) -> None:
    """Alembic misses changes to checks, computed columns and defaults. This does not."""
    migrated = await describe(engine_for("app_migrator"))
    modelled = await describe(database_built_from_models)

    assert migrated - modelled == set(), "only in the migrations"
    assert modelled - migrated == set(), "only in the models"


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
