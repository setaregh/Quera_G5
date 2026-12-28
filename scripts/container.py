"""Runs PostgreSQL's own tools inside the database container, so that nobody has to install them.

Inside the container they connect without a password, so none appears in a list of processes.
"""

import shutil
import subprocess
from typing import BinaryIO

from app.core.config import PROJECT_ROOT, DatabaseLocation

LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost"}


class ContainerError(Exception):
    """The tool did not run or reported an error."""


def check_uses_container(settings: DatabaseLocation) -> None:
    """Otherwise a command would silently work on another database than the backend uses."""
    if settings.db_host not in LOCAL_HOSTS:
        raise ContainerError(
            f"This command works only with the container on this machine, but DB_HOST is "
            f"{settings.db_host}. Use the tools of that server."
        )


def run_in_container(
    *command: str, stdin: BinaryIO | None = None, stdout: BinaryIO | None = None
) -> str:
    """Run one command in the ``db`` container. Returns its output, unless that goes to a file."""
    docker = shutil.which("docker")
    if docker is None:
        raise ContainerError("Docker is not installed or not in the PATH.")
    result = subprocess.run(  # noqa: S603  no shell, and every argument is checked by the caller
        [docker, "compose", "exec", "-T", "db", *command],
        cwd=PROJECT_ROOT,
        stdin=stdin or subprocess.DEVNULL,
        stdout=stdout or subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        lines = result.stderr.decode(errors="replace").strip().splitlines()
        # The other lines can quote rows.
        errors = [line for line in lines if "error" in line.lower() or "not running" in line]
        raise ContainerError("\n".join(errors or lines[-1:]) or f"{command[0]} failed.")
    return (result.stdout or b"").decode()
