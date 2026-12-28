"""The test data matches the project brief and is safe to load at any time."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import TYPE_CHECKING

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import URL

from app.core.admin_settings import load_admin_settings
from app.core.config import Environment
from app.core.passwords import verify_password
from app.db.base import Base
from migrations import seed as test_data
from migrations.seed import TEST_PASSWORD, SeedError, seed
from scripts.reset_dev_db import remove_everything, reset

if TYPE_CHECKING:
    from tests.db.conftest import Connect, Connection

pytestmark = pytest.mark.usefixtures("tables")

DEVELOPMENT = Environment.DEVELOPMENT


@pytest.fixture
def url(database_url: Callable[[str], URL]) -> URL:
    return database_url("app_migrator")


@pytest.fixture
async def owner(connect: Connect) -> Connection:
    return await connect("app_migrator")


async def count_rows(owner: Connection) -> dict[str, int]:
    return {
        table.name: await owner.fetchval(f"SELECT count(*) FROM {table.name}")
        for table in Base.metadata.sorted_tables
    }


async def test_loading_twice_changes_nothing(url: URL, owner: Connection) -> None:
    assert await seed(url, DEVELOPMENT) is True
    once = await count_rows(owner)

    assert await seed(url, DEVELOPMENT) is False

    assert await count_rows(owner) == once


async def test_two_people_loading_at_once_load_it_once(url: URL, owner: Connection) -> None:
    results = await asyncio.gather(seed(url, DEVELOPMENT), seed(url, DEVELOPMENT))

    assert sorted(results) == [False, True]
    assert (await count_rows(owner))["users"] == 4


async def test_failure_halfway_leaves_nothing(
    url: URL, owner: Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fail(*_arguments: object) -> None:
        raise RuntimeError("stopped halfway")

    monkeypatch.setattr(test_data, "add_driver_reports", fail)

    with pytest.raises(RuntimeError, match="stopped halfway"):
        await seed(url, DEVELOPMENT)

    assert set((await count_rows(owner)).values()) == {0}


async def test_production_is_refused(url: URL, owner: Connection) -> None:
    with pytest.raises(SeedError, match="never loaded in production"):
        await seed(url, Environment.PRODUCTION)

    assert (await count_rows(owner))["users"] == 0


async def test_accounts_can_log_in_with_the_documented_password(url: URL, connect: Connect) -> None:
    await seed(url, DEVELOPMENT)
    web = await connect("app_user")

    for username in ("passenger1", "passenger2", "operator1", "operator2"):
        account = await web.fetchrow("SELECT * FROM get_login_credentials($1)", username)
        assert account is not None
        assert account["role"] == username.rstrip("12")
        assert account["is_active"]
        assert verify_password(TEST_PASSWORD, account["password_hash"])


async def test_rides_match_the_brief(url: URL, owner: Connection) -> None:
    await seed(url, DEVELOPMENT)

    rides = await owner.fetch(
        """
        SELECT username, vehicle_id,
               to_char(ended_at AT TIME ZONE 'Asia/Tehran', 'HH24:MI') AS ended
          FROM trips JOIN users ON users.id = passenger_id ORDER BY ended_at DESC
        """
    )

    second, first, *others = rides
    assert (first["username"], first["ended"]) == ("passenger1", "19:24")
    assert (second["username"], second["ended"]) == ("passenger2", "19:51")
    assert first["vehicle_id"] == second["vehicle_id"]
    assert {ride["username"] for ride in others} == {"passenger1", "passenger2"}
    assert len({first["vehicle_id"], *(ride["vehicle_id"] for ride in others)}) == 3


async def test_driver_reports_match_the_brief(url: URL, owner: Connection) -> None:
    """F-71 and F-82 come from one car but are still two items, ready to be merged in a test."""
    await seed(url, DEVELOPMENT)

    rows = await owner.fetch("SELECT * FROM driver_reports ORDER BY tracking_code")

    assert [row["tracking_code"] for row in rows] == ["F-71", "F-82", "F-93"]
    first, duplicate, other = rows
    assert first["vehicle_id"] == duplicate["vehicle_id"] != other["vehicle_id"]
    assert len({row["item_id"] for row in rows}) == 3
    assert all(row["private_mark"] for row in rows)
    assert (await count_rows(owner))["reservations"] == 0


async def test_cases_match_the_brief(url: URL, owner: Connection) -> None:
    await seed(url, DEVELOPMENT)

    rows = await owner.fetch(
        """
        SELECT tracking_code, status, operator.username AS operator,
               last_message_seq = (SELECT count(*) FROM messages WHERE case_id = cases.id)
               AND last_message_seq = (SELECT max(seq) FROM messages WHERE case_id = cases.id)
               AS numbered
          FROM cases LEFT JOIN users AS operator ON operator.id = assigned_operator_id
         ORDER BY tracking_code
        """
    )

    assert [(row["tracking_code"], row["status"], row["operator"]) for row in rows] == [
        ("C-14", "in_progress", "operator1"),
        ("C-15", "in_progress", "operator2"),
        ("C-16", "assistant", None),
        ("C-17", "assistant", None),
        ("C-18", "assistant", None),
        ("C-19", "assistant", None),
        ("C-20", "in_progress", "operator1"),
    ]
    assert all(row["numbered"] for row in rows)


async def test_new_codes_never_clash_with_the_test_data(url: URL, owner: Connection) -> None:
    await seed(url, DEVELOPMENT)

    code = await owner.fetchval(
        "INSERT INTO cases (trip_id, item_type) SELECT id, 'phone' FROM trips LIMIT 1 "
        "RETURNING tracking_code"
    )

    assert int(code.removeprefix("C-")) > 100


async def test_missing_tables_are_explained(url: URL, alembic_config: Config) -> None:
    await remove_everything(url)
    try:
        with pytest.raises(SeedError, match="alembic upgrade head"):
            await seed(url, DEVELOPMENT)
    finally:
        await asyncio.to_thread(command.upgrade, alembic_config, "head")


async def test_reset_rebuilds_a_database_that_migrations_cannot_repair(
    url: URL, owner: Connection
) -> None:
    """For example after switching away from a branch that had its own migration."""
    await owner.execute("UPDATE alembic_version SET version_num = 'unknown'")
    await owner.execute("CREATE TABLE left_by_another_branch (id int)")
    settings = load_admin_settings().model_copy(update={"app_env": DEVELOPMENT})
    assert url.database is not None

    await asyncio.to_thread(reset, settings, url.database)

    assert await owner.fetchval("SELECT to_regclass('left_by_another_branch')") is None
    assert (await count_rows(owner))["cases"] == 7
