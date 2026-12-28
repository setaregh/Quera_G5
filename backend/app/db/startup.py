"""Checks before the web process accepts requests. A wrong setup must not go unnoticed."""

from sqlalchemy import text

from app.core.config import WEB_ROLE, ConfigurationError, WebSettings
from app.db.engine import CONNECTIONS_PER_WORKER, Database
from app.db.schema import require_latest_schema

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
    async with database.request_sessions() as session, session.begin():
        me = (await session.execute(WHO_AM_I)).one()
        _check_role(me.role, can_switch_role=me.can_switch_role)
        _check_connections(settings, me.connection_limit)
        await require_latest_schema(session)


def _check_role(role: str, *, can_switch_role: bool) -> None:
    if role != WEB_ROLE or can_switch_role:
        raise ConfigurationError(
            f"The web process must connect as {WEB_ROLE}, without rights to any other role. "
            f"It is connected as {role}."
        )


def _check_connections(settings: WebSettings, connection_limit: int) -> None:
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
