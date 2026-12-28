"""Deletes everything in the development database, then builds it again with test data.

    uv run python -m scripts.reset_dev_db

Refuses to run outside development or against a database on another machine, and asks first.
"""

import asyncio

from alembic import command
from sqlalchemy import URL, text

from app.core.admin_settings import AdminSettings, load_admin_settings
from app.core.cli import CommandError, run_command
from app.core.config import Environment
from app.db.connection import connect
from app.db.schema import alembic_config
from migrations.seed import seed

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


def check_allowed(settings: AdminSettings) -> None:
    if settings.app_env is not Environment.DEVELOPMENT:
        raise CommandError(f"Reset works only in development, not in {settings.app_env}.")
    if not settings.database_is_local:
        raise CommandError(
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
        raise CommandError("Cancelled. Nothing was deleted.")


async def remove_everything(url: URL) -> None:
    """Drop every table, sequence and function, in one transaction."""
    async with connect(url) as connection, connection.begin():
        await connection.execute(text(DROP_ALL_OBJECTS))


def rebuild(settings: AdminSettings) -> None:
    url = settings.migrator_url()
    asyncio.run(remove_everything(url))
    command.upgrade(alembic_config(url), "head")
    asyncio.run(seed(settings))


def main() -> None:
    settings = load_admin_settings()
    check_allowed(settings)
    confirm(settings.db_name)
    rebuild(settings)
    print("Done. The database is empty except for the test data.")


if __name__ == "__main__":
    run_command(main)
