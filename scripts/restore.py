"""Restores a backup into a new database, and checks the result.

    uv run python -m scripts.restore backups/<file>.dump lost_items_restored

Never changes an existing database. To use the copy, set DB_NAME in .env and restart the backend.
"""

import argparse
import asyncio
import re
from pathlib import Path

from sqlalchemy import URL

from app.core.admin_settings import AdminSettings, load_admin_settings
from app.core.cli import CommandError, run_command
from app.db.connection import connect
from app.db.schema import current_revision, latest_revision
from scripts.check_integrity import check, report
from scripts.container import DatabaseContainer

GRANTS_FILE = "/opt/lost-items/database-grants.sql"


def restore(settings: AdminSettings, backup: Path) -> None:
    """Create the database named in ``settings``, with the owner and rights of the original."""
    container, database = DatabaseContainer(settings), settings.db_name
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", database):
        raise CommandError(
            "Name the new database with lower-case letters, digits and underscores only."
        )
    if not backup.is_file():
        raise CommandError(f"There is no file {backup}.")
    if database in container.psql("postgres", "--command=SELECT datname FROM pg_database").split():
        raise CommandError(
            f'The database "{database}" already exists. Choose another name. Nothing changed.'
        )

    container.psql("postgres", f'--command=CREATE DATABASE "{database}"')
    try:
        # Not default-rights.sql. The backup brings those itself, after the exact rights.
        container.psql(database, f"--file={GRANTS_FILE}")
        with backup.open("rb") as file:
            container.run(
                *("pg_restore", "--username=app_migrator", f"--dbname={database}"),
                *("--format=custom", "--no-owner", "--exit-on-error", "--single-transaction"),
                stdin=file,
            )
    except BaseException:
        # Created a moment ago by this command, and still empty. After Ctrl+C, pg_restore may
        # still be connected to it.
        container.psql("postgres", f'--command=DROP DATABASE "{database}" WITH (FORCE)')
        raise


async def revision_of(url: URL) -> str:
    async with connect(url) as connection:
        return await current_revision(connection)


def main() -> None:
    parser = argparse.ArgumentParser(description="Restore a backup into a new database.")
    parser.add_argument("backup", type=Path)
    parser.add_argument("database", help="a name that is not in use yet")
    arguments = parser.parse_args()

    settings = load_admin_settings().for_database(arguments.database)
    restore(settings, arguments.backup)
    print(f'Restored into the new database "{settings.db_name}".')

    print(f"To use it, set DB_NAME={settings.db_name} in .env and restart the backend.")

    revision, latest = asyncio.run(revision_of(settings.readonly_url())), latest_revision()
    if revision != latest:
        print(f"Its schema is at {revision}, but this code needs {latest}. After switching to it,")
        print("run: uv run alembic upgrade head")
        print("Then look for problems with: uv run python -m scripts.check_integrity")
        return
    findings = asyncio.run(check(settings))
    print(report(settings.db_name, findings))
    if findings:
        raise SystemExit(1)


if __name__ == "__main__":
    run_command(main)
