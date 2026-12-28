"""Runs PostgreSQL's own tools inside the database container, so that nobody has to install them.

Inside the container they connect without a password, so none appears in a list of processes.
"""

import shutil
import subprocess
from typing import BinaryIO

from app.core.cli import CommandError
from app.core.config import PROJECT_ROOT, CommonSettings


class DatabaseContainer:
    """The container that these settings point to. Refuses if they point to another server."""

    def __init__(self, settings: CommonSettings) -> None:
        if not settings.database_is_local:
            raise CommandError(
                f"This command works only with the container on this machine, but DB_HOST is "
                f"{settings.db_host}. Use the tools of that server."
            )

    def run(
        self, *command: str, stdin: BinaryIO | None = None, stdout: BinaryIO | None = None
    ) -> str:
        """Run one command. Returns its output, unless that goes to a file."""
        docker = shutil.which("docker")
        if docker is None:
            raise CommandError("Docker is not installed or not in the PATH.")
        # What the tool reports about an error goes straight to the terminal.
        result = subprocess.run(  # noqa: S603  no shell, and callers check every argument
            [docker, "compose", "exec", "-T", "db", *command],
            cwd=PROJECT_ROOT,
            stdin=stdin or subprocess.DEVNULL,
            stdout=stdout or subprocess.PIPE,
            check=False,
        )
        if result.returncode != 0:
            raise CommandError(f"{command[0]} failed.")
        return (result.stdout or b"").decode()

    def psql(self, database: str, *arguments: str) -> str:
        """Run SQL as the superuser."""
        return self.run(
            *("psql", "--username=postgres", f"--dbname={database}", "--no-psqlrc"),
            *("--quiet", "--tuples-only", "--no-align", "--set=ON_ERROR_STOP=1"),
            *arguments,
        )
