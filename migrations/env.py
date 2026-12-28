"""Runs migrations as ``app_migrator``, which owns every table."""

import asyncio
from logging.config import fileConfig
from typing import Any, Literal

from alembic import context
from sqlalchemy import URL, Connection, NullPool, text
from sqlalchemy.ext.asyncio import create_async_engine

import app.models  # noqa: F401  Registers every table on Base.metadata
from app.core.admin_settings import load_admin_settings
from app.db.base import Base, TextEnum

config = context.config
target_metadata = Base.metadata

# Any fixed number. Two migration runs that use the same number cannot overlap.
MIGRATION_LOCK_ID = 7_305_118


def database_url() -> URL:
    settings = load_admin_settings()
    return URL.create(
        "postgresql+asyncpg",
        username="app_migrator",
        password=settings.db_migrator_password.get_secret_value(),
        host=settings.db_host,
        port=settings.db_port,
        # The automated tests choose the test database here.
        database=config.attributes.get("database_name", settings.db_name),
    )


def render_item(type_: str, obj: Any, autogen_context: Any) -> str | Literal[False]:  # noqa: ANN401
    """Write our text-based enums as plain text, so old migrations never depend on app code."""
    if type_ == "type" and isinstance(obj, TextEnum):
        return "sa.Text()"
    return False


def run_offline() -> None:
    """Print the SQL instead of running it, for ``alembic upgrade head --sql``."""
    context.configure(
        dialect_name="postgresql",
        target_metadata=target_metadata,
        literal_binds=True,
        transaction_per_migration=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_with(connection: Connection) -> None:
    # Held until the connection closes. A second run gives up after the role's lock_timeout.
    connection.execute(text("SELECT pg_advisory_lock(:id)"), {"id": MIGRATION_LOCK_ID})
    connection.commit()

    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        transaction_per_migration=True,
        render_item=render_item,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_online() -> None:
    engine = create_async_engine(database_url(), poolclass=NullPool, hide_parameters=True)
    try:
        async with engine.connect() as connection:
            await connection.run_sync(run_with)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    run_offline()
else:
    # Tests configure their own logging.
    if config.config_file_name and "database_name" not in config.attributes:
        fileConfig(config.config_file_name, disable_existing_loggers=False)
    asyncio.run(run_online())
