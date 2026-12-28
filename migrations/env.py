"""Runs migrations as ``app_migrator``, which owns every table."""

import asyncio
from logging.config import fileConfig
from typing import Any, Literal

from alembic import context
from sqlalchemy import Connection, text

import app.models  # noqa: F401  Registers every table on Base.metadata
from app.core.admin_settings import load_admin_settings
from app.db.base import Base, TextEnum
from app.db.connection import connect
from app.db.schema import chosen_url

config = context.config
target_metadata = Base.metadata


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
    connection.execute(text("SELECT pg_advisory_lock(hashtext('migrations'))"))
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
    url = chosen_url(config) or load_admin_settings().migrator_url()
    async with connect(url) as connection:
        await connection.run_sync(run_with)


# Set only when the alembic command runs this file. Python code that does has its own logging.
if config.cmd_opts is not None and config.config_file_name:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

if context.is_offline_mode():
    run_offline()
else:
    asyncio.run(run_online())
