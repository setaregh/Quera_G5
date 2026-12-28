"""Restores a backup into a new database, and checks the result.

    uv run python -m scripts.restore backups/<file>.dump lost_items_restored

Never changes an existing database. To use the copy, set DB_NAME in .env and restart the backend.
"""

import argparse
import asyncio
import re
from pathlib import Path

import asyncpg
from alembic.config import Config
from alembic.script import ScriptDirectory

from app.core.admin_settings import AdminSettings, load_admin_settings
from app.core.config import PROJECT_ROOT, ConfigurationError
from scripts.check_integrity import CheckFailedError, find_problems, report
from scripts.container import ContainerError, check_uses_container, run_in_container

GRANTS_FILE = "/opt/lost-items/database-grants.sql"


class RestoreError(Exception):
    """No new database was left behind."""


def psql(database: str, *arguments: str) -> str:
    return run_in_container(
        *("psql", "--username=postgres", f"--dbname={database}", "--no-psqlrc"),
        *("--quiet", "--tuples-only", "--no-align", "--set=ON_ERROR_STOP=1"),
        *arguments,
    )


def restore(backup: Path, database: str) -> None:
    """Create ``database`` from the backup, with the same owner and rights as the original."""
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", database):
        raise RestoreError(
            "Name the new database with lower-case letters, digits and underscores only."
        )
    if not backup.is_file():
        raise RestoreError(f"There is no file {backup}.")
    if database in psql("postgres", "--command=SELECT datname FROM pg_database").split():
        raise RestoreError(
            f'The database "{database}" already exists. Choose another name. Nothing changed.'
        )

    psql("postgres", f'--command=CREATE DATABASE "{database}"')
    try:
        # Not default-rights.sql. The backup brings those itself, after the exact rights.
        psql(database, f"--file={GRANTS_FILE}")
        with backup.open("rb") as file:
            run_in_container(
                *("pg_restore", "--username=app_migrator", f"--dbname={database}"),
                *("--format=custom", "--no-owner", "--exit-on-error", "--single-transaction"),
                stdin=file,
            )
    except BaseException:
        # Created a moment ago by this command, and still empty
        psql("postgres", f'--command=DROP DATABASE "{database}"')
        raise


async def schema_version(settings: AdminSettings, database: str) -> str | None:
    url = settings.readonly_url(database)
    connection = await asyncpg.connect(
        host=url.host,
        port=url.port,
        database=database,
        user=url.username,
        password=str(url.password),
        timeout=5,
    )
    try:
        version: str | None = await connection.fetchval("SELECT version_num FROM alembic_version")
        return version
    finally:
        await connection.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Restore a backup into a new database.")
    parser.add_argument("backup", type=Path)
    parser.add_argument("database", help="a name that is not in use yet")
    arguments = parser.parse_args()
    database: str = arguments.database
    try:
        settings = load_admin_settings()
        check_uses_container(settings)
        restore(arguments.backup, database)
        findings = asyncio.run(find_problems(settings.readonly_url(database)))
        version = asyncio.run(schema_version(settings, database))
    except (ConfigurationError, RestoreError, CheckFailedError) as error:
        raise SystemExit(str(error)) from None
    except (ContainerError, OSError) as error:
        raise SystemExit(f"The backup was not restored. {error}") from None

    print(f'Restored into the new database "{database}".')
    print(report(database, findings))
    latest = ScriptDirectory.from_config(Config(PROJECT_ROOT / "alembic.ini")).get_current_head()
    if version != latest:
        print(f"Its schema is at {version}, but this code needs {latest}. After switching to it,")
        print("run: uv run alembic upgrade head")
    print(f"To use it, set DB_NAME={database} in .env and restart the backend.")
    if findings:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
