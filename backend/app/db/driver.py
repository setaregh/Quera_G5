"""How PostgreSQL's own errors arrive in Python."""

import asyncpg
from sqlalchemy.exc import DBAPIError


def driver_error(error: BaseException) -> asyncpg.PostgresError | None:
    """The error that PostgreSQL reported for a statement, or None if it did not report one."""
    cause = error.orig.__cause__ if isinstance(error, DBAPIError) and error.orig else None
    return cause if isinstance(cause, asyncpg.PostgresError) else None
