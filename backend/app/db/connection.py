"""Opens connections, for the web process and for commands."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import asyncpg
from sqlalchemy import URL, Dialect, NullPool, event
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine

from app.core.cli import CommandError
from app.core.config import ConfigurationError
from app.db.driver import driver_error


class DatabaseUnavailableError(ConfigurationError):
    """No connection could be opened."""


def create_engine(url: URL, **options: Any) -> AsyncEngine:  # noqa: ANN401  SQLAlchemy's options
    engine = create_async_engine(url, hide_parameters=True, **options)
    event.listen(engine.sync_engine, "do_connect", _open_connection)
    return engine


def _open_connection(
    dialect: Dialect, _record: object, arguments: list[Any], options: dict[str, Any]
) -> Any:  # noqa: ANN401  SQLAlchemy defines this function
    try:
        return dialect.connect(*arguments, **options)
    except OSError as error:
        raise DatabaseUnavailableError(
            f"The database is not reachable. On this machine, run: docker compose up -d --wait\n"
            f"Reason: {error or type(error).__name__}"
        ) from error
    except (asyncpg.PostgresError, asyncpg.InterfaceError) as error:
        raise DatabaseUnavailableError(f"The database refused the connection: {error}") from error


@asynccontextmanager
async def connect(url: URL) -> AsyncIterator[AsyncConnection]:
    """One connection for a command."""
    engine = create_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            yield connection
    except DBAPIError as error:
        if isinstance(driver_error(error), asyncpg.LockNotAvailableError):
            raise CommandError(
                "Another program is using the database. Stop the backend and any open "
                "transaction, then try again."
            ) from None
        raise
    finally:
        await engine.dispose()
