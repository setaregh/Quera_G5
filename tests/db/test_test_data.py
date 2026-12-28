"""The test data matches the project brief and is safe to load at any time."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest
from alembic import command
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core.admin_settings import AdminSettings
from app.core.cli import CommandError, run_command
from app.core.config import Environment
from app.core.passwords import verify_password
from app.db.base import Base
from app.db.connection import connect as connect_as_command
from app.db.schema import alembic_config
from migrations.seed import TEST_PASSWORD, seed
from scripts import reset_dev_db
from scripts.reset_dev_db import rebuild, remove_everything

if TYPE_CHECKING:
    from tests.db.connections import Connect, Connection

pytestmark = pytest.mark.usefixtures("tables")


@pytest.fixture
async def owner(connect: Connect) -> Connection:
    return await connect("app_migrator")


async def count_rows(owner: Connection) -> dict[str, int]:
    return {
        table.name: await owner.fetchval(f"SELECT count(*) FROM {table.name}")
        for table in Base.metadata.sorted_tables
    }


async def test_loading_twice_changes_nothing(
    admin_settings: AdminSettings, owner: Connection
) -> None:
    assert await seed(admin_settings) is True
    once = await count_rows(owner)

    assert await seed(admin_settings) is False

    assert await count_rows(owner) == once


async def test_two_people_loading_at_once_load_it_once(
    admin_settings: AdminSettings, owner: Connection
) -> None:
    results = await asyncio.gather(seed(admin_settings), seed(admin_settings))

    assert sorted(results) == [False, True]
    assert (await count_rows(owner))["users"] == 4


async def test_failure_halfway_leaves_nothing(
    admin_settings: AdminSettings, owner: Connection
) -> None:
    await owner.execute("ALTER TABLE driver_reports ADD CONSTRAINT stop CHECK (false)")
    try:
        with pytest.raises(IntegrityError):
            await seed(admin_settings)
    finally:
        await owner.execute("ALTER TABLE driver_reports DROP CONSTRAINT stop")

    assert set((await count_rows(owner)).values()) == {0}


async def test_production_is_refused(admin_settings: AdminSettings, owner: Connection) -> None:
    production = admin_settings.model_copy(update={"app_env": Environment.PRODUCTION})
    with pytest.raises(CommandError, match="never loaded in production"):
        await seed(production)

    assert (await count_rows(owner))["users"] == 0


async def test_accounts_can_log_in_with_the_documented_password(
    admin_settings: AdminSettings, connect: Connect
) -> None:
    await seed(admin_settings)
    web = await connect("app_user")

    for username in ("passenger1", "passenger2", "operator1", "operator2"):
        account = await web.fetchrow("SELECT * FROM get_login_credentials($1)", username)
        assert account is not None
        assert account["role"] == username.rstrip("12")
        assert account["is_active"]
        assert await verify_password(TEST_PASSWORD, account["password_hash"])


async def test_rides_match_the_brief(admin_settings: AdminSettings, owner: Connection) -> None:
    await seed(admin_settings)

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


async def test_driver_reports_match_the_brief(
    admin_settings: AdminSettings, owner: Connection
) -> None:
    """F-71 and F-82 come from one car but are still two items, ready to be merged in a test."""
    await seed(admin_settings)

    rows = await owner.fetch("SELECT * FROM driver_reports ORDER BY tracking_code")

    assert [row["tracking_code"] for row in rows] == ["F-71", "F-82", "F-93"]
    first, duplicate, other = rows
    assert first["vehicle_id"] == duplicate["vehicle_id"] != other["vehicle_id"]
    assert len({row["item_id"] for row in rows}) == 3
    assert all(row["private_mark"] for row in rows)
    assert (await count_rows(owner))["reservations"] == 0


async def test_cases_match_the_brief(admin_settings: AdminSettings, owner: Connection) -> None:
    await seed(admin_settings)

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


async def test_new_codes_never_clash_with_the_test_data(
    admin_settings: AdminSettings, owner: Connection
) -> None:
    await seed(admin_settings)

    code = await owner.fetchval(
        "INSERT INTO cases (trip_id, item_type) SELECT id, 'phone' FROM trips LIMIT 1 "
        "RETURNING tracking_code"
    )

    assert int(code.removeprefix("C-")) > 100


async def test_missing_tables_are_explained(admin_settings: AdminSettings) -> None:
    url = admin_settings.migrator_url()
    await remove_everything(url)
    try:
        with pytest.raises(CommandError, match="alembic upgrade head"):
            await seed(admin_settings)
    finally:
        await asyncio.to_thread(command.upgrade, alembic_config(url), "head")


async def test_reset_rebuilds_a_database_that_migrations_cannot_repair(
    admin_settings: AdminSettings, owner: Connection
) -> None:
    """For example after switching away from a branch that had its own migration."""
    await owner.execute("UPDATE alembic_version SET version_num = 'unknown'")
    await owner.execute("CREATE TABLE left_by_another_branch (id int)")

    await asyncio.to_thread(rebuild, admin_settings)

    assert await owner.fetchval("SELECT to_regclass('left_by_another_branch')") is None
    assert (await count_rows(owner))["cases"] == 7


@pytest.mark.parametrize(
    ("environment", "answer", "refusal"),
    [
        ("development", "yes", "Nothing was deleted"),
        ("test", "lost_items_test", "only in development"),
    ],
)
async def test_reset_command_refuses_before_it_deletes(
    admin_settings: AdminSettings,
    owner: Connection,
    monkeypatch: pytest.MonkeyPatch,
    environment: str,
    answer: str,
    refusal: str,
) -> None:
    await seed(admin_settings)
    before = await count_rows(owner)
    monkeypatch.setenv("DB_NAME", admin_settings.db_name)
    monkeypatch.setenv("DB_HOST", "127.0.0.1")
    monkeypatch.setenv("APP_ENV", environment)
    monkeypatch.setattr("builtins.input", lambda _question: answer)

    with pytest.raises(SystemExit, match=refusal):
        await asyncio.to_thread(run_command, reset_dev_db.main)

    assert await count_rows(owner) == before


async def test_table_in_use_is_explained(admin_settings: AdminSettings, owner: Connection) -> None:
    async def lock_cases_too() -> None:
        async with connect_as_command(admin_settings.migrator_url()) as second, second.begin():
            await second.execute(text("SET LOCAL lock_timeout = '50ms'"))
            await second.execute(text("LOCK TABLE cases"))

    async with owner.transaction():
        await owner.execute("LOCK TABLE cases")
        with pytest.raises(CommandError, match="Another program is using the database"):
            await lock_cases_too()
