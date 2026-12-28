"""Saves a copy of the database in one compressed file.

    uv run python -m scripts.backup [folder]

The file holds personal data. Keep it encrypted, and on another machine.
"""

import argparse
import os
from datetime import UTC, datetime
from pathlib import Path

from app.core.config import PROJECT_ROOT, ConfigurationError, load_web_settings
from scripts.container import ContainerError, check_uses_container, run_in_container

DEFAULT_FOLDER = PROJECT_ROOT / "backups"


def back_up(database: str, folder: Path) -> Path:
    """Write the backup, check that it can be read, and only then give it its final name."""
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = folder / f"{database}-{datetime.now(UTC):%Y%m%dT%H%M%SZ}.dump"
    partial = target.with_suffix(".partial.dump")
    try:
        # Only this user may read it.
        descriptor = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as file:
            run_in_container(
                *("pg_dump", "--username=app_readonly", "--format=custom", f"--dbname={database}"),
                stdout=file,
            )
        with partial.open("rb") as file:
            contents = run_in_container("pg_restore", "--list", stdin=file)
        if "TABLE DATA public cases" not in contents:
            raise ContainerError(f'The database "{database}" has no tables to back up.')
        partial.rename(target)
    finally:
        partial.unlink(missing_ok=True)
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description="Save a copy of the database.")
    parser.add_argument("folder", nargs="?", type=Path, default=DEFAULT_FOLDER)
    arguments = parser.parse_args()
    try:
        settings = load_web_settings()
        check_uses_container(settings)
        target = back_up(settings.db_name, arguments.folder)
    except (ConfigurationError, ContainerError, OSError) as error:
        raise SystemExit(f"No backup was made. {error}") from None
    print(f"Saved {target} ({target.stat().st_size / 1024:.0f} KB).")
    print("It holds personal data. Keep it encrypted, and on another machine.")


if __name__ == "__main__":
    main()
