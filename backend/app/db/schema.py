"""Which migration the database is at, and which one this code needs."""

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import URL, text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession

from app.core.config import PROJECT_ROOT, ConfigurationError

_URL = "url"


def alembic_config(url: URL | None = None) -> Config:
    """For running migrations from Python, on the configured database unless a URL is given."""
    config = Config(PROJECT_ROOT / "alembic.ini")
    config.attributes[_URL] = url
    return config


def chosen_url(config: Config) -> URL | None:
    """What ``alembic_config`` was given. Only ``migrations/env.py`` needs this."""
    url: URL | None = config.attributes.get(_URL)
    return url


def latest_revision() -> str | None:
    return ScriptDirectory.from_config(alembic_config()).get_current_head()


async def current_revision(connection: AsyncConnection | AsyncSession) -> str:
    """The last migration that ran, or a ``ConfigurationError`` if none did."""
    if await connection.scalar(text("SELECT to_regclass('alembic_version')")) is None:
        raise ConfigurationError("The database has no tables yet. Run: uv run alembic upgrade head")
    revision: str = await connection.scalar(text("SELECT version_num FROM alembic_version"))
    return revision


async def require_latest_schema(connection: AsyncConnection | AsyncSession) -> None:
    current, latest = await current_revision(connection), latest_revision()
    if current != latest:
        raise ConfigurationError(
            f"The database schema is at {current}, but this code needs {latest}. "
            "Run: uv run alembic upgrade head"
        )
