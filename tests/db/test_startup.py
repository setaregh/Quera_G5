"""The web process does not start with a setup that would fail or be unsafe later."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import pytest
from pydantic import SecretStr
from sqlalchemy import URL

from app.core.config import ConfigurationError, DatabaseEncryption, WebSettings
from app.main import create_app
from tests.db.connections import open_connections
from tests.web import running

if TYPE_CHECKING:
    from tests.db.connections import Connect

pytestmark = pytest.mark.usefixtures("migrated_database")


async def start(settings: WebSettings) -> None:
    """Start and stop the application the way the web server does it."""
    async with running(create_app(settings)):
        pass


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"web_concurrency": 3}, "MAX_WEB_WORKERS allows 2"),
        ({"max_web_workers": 1000}, "Raise the limit of the role first"),
        ({"db_password": SecretStr("a-wrong-password")}, "password authentication failed"),
        ({"db_name": "no_such_database"}, "does not exist"),
        ({"db_port": 1}, "not reachable"),
    ],
)
async def test_wrong_setup_does_not_start(
    web_settings: WebSettings, changes: dict[str, object], problem: str
) -> None:
    with pytest.raises(ConfigurationError, match=problem) as caught:
        await start(web_settings.model_copy(update=changes))

    assert "a-wrong-password" not in str(caught.value)


async def test_another_role_does_not_start(
    web_settings: WebSettings,
    database_url: Callable[..., URL],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(WebSettings, "database_url", lambda _self: database_url("app_migrator"))

    with pytest.raises(ConfigurationError, match="must connect as app_user"):
        await start(web_settings)


async def test_role_that_can_become_another_does_not_start(
    web_settings: WebSettings, connect: Connect
) -> None:
    postgres = await connect("postgres")
    await postgres.execute("GRANT app_provisioner TO app_user")
    try:
        with pytest.raises(ConfigurationError, match="without rights to any other role"):
            await start(web_settings)
    finally:
        await postgres.execute("REVOKE app_provisioner FROM app_user")


@pytest.mark.parametrize("revision", ["an-older-one", None])
async def test_outdated_schema_does_not_start(
    web_settings: WebSettings, connect: Connect, revision: str | None
) -> None:
    owner = await connect("app_migrator")
    current = await owner.fetchval("SELECT version_num FROM alembic_version")
    if revision:
        await owner.execute("UPDATE alembic_version SET version_num = $1", revision)
    else:
        await owner.execute("ALTER TABLE alembic_version RENAME TO hidden")
    try:
        with pytest.raises(ConfigurationError, match="alembic upgrade head"):
            await start(web_settings)
    finally:
        if revision:
            await owner.execute("UPDATE alembic_version SET version_num = $1", current)
        else:
            await owner.execute("ALTER TABLE hidden RENAME TO alembic_version")


async def test_failed_start_closes_its_connections(
    web_settings: WebSettings, connect: Connect
) -> None:
    with pytest.raises(ConfigurationError):
        await start(web_settings.model_copy(update={"max_web_workers": 1000}))

    assert await open_connections(await connect("postgres")) == 0


async def test_role_without_a_connection_limit_does_not_start(
    web_settings: WebSettings, connect: Connect
) -> None:
    """The number of workers could then use up the connections of everybody else."""
    postgres = await connect("postgres")
    limit = await postgres.fetchval("SELECT rolconnlimit FROM pg_roles WHERE rolname = 'app_user'")
    await postgres.execute("ALTER ROLE app_user CONNECTION LIMIT -1")
    try:
        with pytest.raises(ConfigurationError, match="Raise the limit"):
            await start(web_settings)
    finally:
        await postgres.execute(f"ALTER ROLE app_user CONNECTION LIMIT {limit}")


async def test_encryption_setting_reaches_the_database(web_settings: WebSettings) -> None:
    """The development container has no certificate, so an encrypted connection must fail."""
    encrypted = web_settings.model_copy(update={"db_ssl": DatabaseEncryption.REQUIRE})

    with pytest.raises(ConfigurationError, match="not reachable"):
        await start(encrypted)
