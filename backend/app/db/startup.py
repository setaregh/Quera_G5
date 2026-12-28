"""Checks before the web process accepts requests. A wrong setup must not go unnoticed."""

import asyncpg
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import PROJECT_ROOT, ConfigurationError, WebSettings
from app.db.engine import CONNECTIONS_PER_WORKER, Database

WEB_ROLE = "app_user"

# During a rolling restart, every old worker can still run next to its replacement.
RESTART_OVERLAP = 2

WHO_AM_I = text(
    """
    SELECT current_user AS role,
           rolconnlimit AS connection_limit,
           EXISTS (SELECT 1 FROM pg_auth_members WHERE member = pg_roles.oid) AS can_switch_role
      FROM pg_roles WHERE rolname = current_user
    """
)


async def check_setup(database: Database, settings: WebSettings) -> None:
    """Raise ``ConfigurationError`` if this process must not start."""
    try:
        async with database.request_sessions() as session, session.begin():
            me = (await session.execute(WHO_AM_I)).one()
            check_role(me.role, can_switch_role=me.can_switch_role)
            check_connections(settings, me.connection_limit)
            check_schema(await schema_revision(session))
    except (ConnectionError, TimeoutError):
        raise ConfigurationError(
            "The database is not reachable. Run: docker compose up -d --wait"
        ) from None
    except (DBAPIError, asyncpg.PostgresError) as error:
        cause = getattr(error.orig, "__cause__", None) if isinstance(error, DBAPIError) else error
        reason = type(cause or error).__name__
        raise ConfigurationError(f"The database refused the web process: {reason}") from None


async def schema_revision(session: AsyncSession) -> str | None:
    """The last migration that ran, or None if there are no tables yet."""
    if await session.scalar(text("SELECT to_regclass('alembic_version')")) is None:
        return None
    revision: str | None = await session.scalar(text("SELECT version_num FROM alembic_version"))
    return revision


def check_role(role: str, *, can_switch_role: bool) -> None:
    if role != WEB_ROLE or can_switch_role:
        raise ConfigurationError(
            f"The web process must connect as {WEB_ROLE}, without rights to any other role. "
            f"It is connected as {role}."
        )


def check_connections(settings: WebSettings, connection_limit: int) -> None:
    if settings.web_concurrency > settings.max_web_workers:
        raise ConfigurationError(
            f"WEB_CONCURRENCY is {settings.web_concurrency}, but MAX_WEB_WORKERS allows "
            f"{settings.max_web_workers}."
        )
    needed = settings.max_web_workers * RESTART_OVERLAP * CONNECTIONS_PER_WORKER
    if needed > connection_limit:
        raise ConfigurationError(
            f"{settings.max_web_workers} workers can need {needed} connections during a restart, "
            f"but the role {WEB_ROLE} is limited to {connection_limit}. "
            "Raise the limit of the role first, or lower MAX_WEB_WORKERS."
        )


def check_schema(revision: str | None) -> None:
    latest = ScriptDirectory(str(PROJECT_ROOT / "migrations")).get_current_head()
    if revision != latest:
        raise ConfigurationError(
            f"The database schema is at {revision or 'no migration'}, but this code needs "
            f"{latest}. Run: uv run alembic upgrade head"
        )
