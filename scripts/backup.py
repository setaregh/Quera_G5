"""Saves a copy of the database in one compressed file.

    uv run python -m scripts.backup [folder]

The file holds personal data. Keep it encrypted, and on another machine.
"""

import argparse
import asyncio
import os
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import URL

from app.core.admin_settings import AdminSettings, load_admin_settings
from app.core.cli import run_command
from app.core.config import PROJECT_ROOT
from app.db.connection import connect
from app.db.schema import current_revision
from scripts.container import DatabaseContainer

DEFAULT_FOLDER = PROJECT_ROOT / "backups"


async def require_tables(url: URL) -> None:
    async with connect(url) as connection:
        await current_revision(connection)


def back_up(settings: AdminSettings, folder: Path) -> Path:
    """Write the backup, check that it can be read, and only then give it its final name."""
    container = DatabaseContainer(settings)
    asyncio.run(require_tables(settings.readonly_url()))

    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = folder / f"{settings.db_name}-{datetime.now(UTC):%Y%m%dT%H%M%SZ}.dump"
    partial = target.with_suffix(".partial.dump")
    descriptor = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as file:
            container.run(
                *("pg_dump", "--username=app_readonly", "--format=custom"),
                f"--dbname={settings.db_name}",
                stdout=file,
            )
        with partial.open("rb") as file:
            container.run("pg_restore", "--list", stdin=file)
        partial.rename(target)
    finally:
        partial.unlink(missing_ok=True)
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description="Save a copy of the database.")
    parser.add_argument("folder", nargs="?", type=Path, default=DEFAULT_FOLDER)
    arguments = parser.parse_args()

    target = back_up(load_admin_settings(), arguments.folder)
    print(f"Saved {target} ({target.stat().st_size / 1024:.0f} KB).")
    print("It holds personal data. Keep it encrypted, and on another machine.")


if __name__ == "__main__":
    run_command(main)
