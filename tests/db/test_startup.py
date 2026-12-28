"""The web process does not start with a setup that would fail or be unsafe later."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import pytest
from pydantic import SecretStr
from sqlalchemy import URL

from app.core.config import ConfigurationError, DatabaseEncryption, WebSettings
from app.db import startup
from app.db.engine import create_database
from app.db.startup import check_connections, check_role, check_setup
from app.main import create_app

if TYPE_CHECKING:
    from tests.db.conftest import Connect

pytestmark = pytest.mark.usefixtures("migrated_database")


async def start(settings: WebSettings) -> None:
    """Start and stop the application the way the web server does it."""
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        pass


async def test_correct_setup_starts(web_settings: WebSettings) -> None:
    await start(web_settings)


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"web_concurrency": 3}, "MAX_WEB_WORKERS allows 2"),
        ({"max_web_workers": 3}, "can need 60 connections .* limited to 45"),
        ({"db_password": SecretStr("a-wrong-password")}, "InvalidPasswordError"),
        ({"db_name": "no_such_database"}, "InvalidCatalogNameError"),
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
    database_url: Callable[[str], URL],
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
    web_settings: WebSettings, connect: Connect, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fail(*_arguments: object) -> None:
        raise ConfigurationError("stop here")

    monkeypatch.setattr(startup, "schema_revision", fail)
    with pytest.raises(ConfigurationError, match="stop here"):
        await start(web_settings)

    postgres = await connect("postgres")
    left_open = "SELECT count(*) FROM pg_stat_activity WHERE application_name LIKE 'lost-items%'"
    assert await postgres.fetchval(f"{left_open} AND datname = current_database()") == 0


async def test_encryption_setting_reaches_the_database(web_settings: WebSettings) -> None:
    """The development container has no certificate, so an encrypted connection must fail."""
    settings = web_settings.model_copy(update={"db_ssl": DatabaseEncryption.REQUIRE})
    database = create_database(settings)
    try:
        with pytest.raises(ConfigurationError):
            await check_setup(database, settings)
    finally:
        await database.close()


def test_role_without_a_limit_does_not_start(web_settings: WebSettings) -> None:
    """PostgreSQL reports no limit as -1, and the plan then has nothing to rely on."""
    with pytest.raises(ConfigurationError, match="limited to -1"):
        check_connections(web_settings, -1)


def test_role_check() -> None:
    check_role("app_user", can_switch_role=False)

    with pytest.raises(ConfigurationError):
        check_role("postgres", can_switch_role=False)
