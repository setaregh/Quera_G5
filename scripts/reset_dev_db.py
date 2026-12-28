"""Deletes everything in the development database, then builds it again with test data.

    uv run python -m scripts.reset_dev_db

Refuses to run outside development or against a database on another machine, and asks first.
"""

import asyncio

import asyncpg
from alembic import command
from alembic.config import Config
from sqlalchemy import URL, NullPool, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.admin_settings import AdminSettings, load_admin_settings
from app.core.config import PROJECT_ROOT, ConfigurationError, Environment
from migrations.seed import SeedError, seed

LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost"}

# Works even when the database was left by a migration that this branch does not have, which
# "alembic downgrade" cannot undo.
DROP_ALL_OBJECTS = """
    DO $$
    DECLARE item record;
    BEGIN
        FOR item IN SELECT oid::regclass AS name FROM pg_class
                     WHERE relnamespace = 'public'::regnamespace AND relkind = 'r'
        LOOP EXECUTE 'DROP TABLE ' || item.name || ' CASCADE'; END LOOP;
        FOR item IN SELECT oid::regclass AS name FROM pg_class
                     WHERE relnamespace = 'public'::regnamespace AND relkind = 'S'
        LOOP EXECUTE 'DROP SEQUENCE ' || item.name; END LOOP;
        FOR item IN SELECT oid::regprocedure AS name FROM pg_proc
                     WHERE pronamespace = 'public'::regnamespace
        LOOP EXECUTE 'DROP FUNCTION ' || item.name || ' CASCADE'; END LOOP;
    END $$
"""


class ResetRefusedError(Exception):
    """Nothing was deleted."""


def check_allowed(settings: AdminSettings) -> None:
    if settings.app_env is not Environment.DEVELOPMENT:
        raise ResetRefusedError(f"Reset works only in development, not in {settings.app_env}.")
    if settings.db_host not in LOCAL_HOSTS:
        raise ResetRefusedError(
            f"Reset works only for a database on this machine, not on {settings.db_host}."
        )


def confirm(database: str) -> None:
    """Ask for the name of the database, so that a stray Enter deletes nothing."""
    print(f'This deletes everything in the database "{database}" and loads the test data again.')
    try:
        answer = input(f"Type {database} to continue: ")
    except EOFError:
        answer = ""
    if answer.strip() != database:
        raise ResetRefusedError("Cancelled. Nothing was deleted.")


async def remove_everything(url: URL) -> None:
    """Drop every table, sequence and function, in one transaction."""
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            await connection.execute(text(DROP_ALL_OBJECTS))
    except OSError:
        raise ResetRefusedError(
            "The database is not reachable. Run: docker compose up -d --wait"
        ) from None
    except DBAPIError as error:
        if isinstance(getattr(error.orig, "__cause__", None), asyncpg.LockNotAvailableError):
            raise ResetRefusedError(
                "Another program is using the database. Stop the backend and any open "
                "transaction, then try again. Nothing was deleted."
            ) from None
        raise
    finally:
        await engine.dispose()


def migrate(database: str) -> None:
    config = Config(PROJECT_ROOT / "alembic.ini")
    config.attributes["database_name"] = database
    command.upgrade(config, "head")


def reset(settings: AdminSettings, database: str) -> None:
    check_allowed(settings)
    url = settings.migrator_url(database)
    asyncio.run(remove_everything(url))
    migrate(database)
    asyncio.run(seed(url, settings.app_env))


def main() -> None:
    try:
        settings = load_admin_settings()
        check_allowed(settings)
        confirm(settings.db_name)
        reset(settings, settings.db_name)
    except (ConfigurationError, ResetRefusedError, SeedError) as error:
        raise SystemExit(str(error)) from None
    print("Done. The database is empty except for the test data.")


if __name__ == "__main__":
    main()
