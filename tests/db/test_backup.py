"""A restored copy has the same data, rules and rights, and the backend runs on it."""

from __future__ import annotations

import asyncio
import stat
import sys
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING

import asyncpg
import httpx
import pytest
from sqlalchemy import URL

from app.core.config import Environment, WebSettings
from app.db.base import Base
from app.main import create_app
from migrations.seed import seed
from scripts.backup import back_up
from scripts.check_integrity import find_problems
from scripts.container import ContainerError, check_uses_container
from scripts.restore import RestoreError, psql, restore, schema_version
from tests.db.records import Records

if TYPE_CHECKING:
    from app.core.admin_settings import AdminSettings
    from tests.db.conftest import Connection

    ConnectTo = Callable[[str, str], Awaitable[Connection]]

FACTS = {
    "constraints": """
        SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid) FROM pg_constraint
         WHERE connamespace = 'public'::regnamespace""",
    "indexes": "SELECT indexname, indexdef FROM pg_indexes WHERE schemaname = 'public'",
    "triggers": "SELECT tgname, pg_get_triggerdef(oid) FROM pg_trigger WHERE NOT tgisinternal",
    "functions": """
        SELECT proname, pg_get_functiondef(oid), proowner::regrole::text, proacl::text
          FROM pg_proc WHERE pronamespace = 'public'::regnamespace""",
    "columns": """
        SELECT attrelid::regclass::text, attname, format_type(atttypid, atttypmod), attnotnull,
               pg_get_expr(adbin, adrelid), attacl::text
          FROM pg_attribute JOIN pg_class ON pg_class.oid = attrelid
          LEFT JOIN pg_attrdef ON adrelid = attrelid AND adnum = attnum
         WHERE relnamespace = 'public'::regnamespace AND relkind = 'r'
           AND attnum > 0 AND NOT attisdropped""",
    "owners and rights": """
        SELECT relname, relkind::text, relowner::regrole::text, relacl::text FROM pg_class
         WHERE relnamespace = 'public'::regnamespace AND relkind IN ('r', 'S')""",
    "schema rights": """
        SELECT nspowner::regrole::text, nspacl::text FROM pg_namespace WHERE nspname = 'public'""",
    "rights of new tables": """
        SELECT defaclrole::regrole::text, defaclnamespace::regnamespace::text,
               defaclobjtype::text, defaclacl::text FROM pg_default_acl""",
    "database rights": """
        SELECT datacl::text FROM pg_database WHERE datname = current_database()""",
    "sequences": """
        SELECT sequencename, last_value FROM pg_sequences WHERE schemaname = 'public'""",
}


async def describe(connection: Connection) -> dict[str, set[tuple[object, ...]]]:
    """Everything that matters about a database, including every row."""
    facts = {
        name: {tuple(row) for row in await connection.fetch(query)} for name, query in FACTS.items()
    }
    for table in [*Base.metadata.tables, "alembic_version"]:
        rows = await connection.fetch(f"SELECT t::text FROM {table} AS t")
        facts[f"rows in {table}"] = {tuple(row) for row in rows}
    return facts


@pytest.fixture
def copy_name(web_settings: WebSettings) -> Iterator[str]:
    """The name of a database that does not exist yet, and is removed after the test."""
    name = f"{web_settings.db_name}_copy"
    assert name.endswith("_test_copy")
    psql("postgres", f'--command=DROP DATABASE IF EXISTS "{name}"')
    yield name
    psql("postgres", f'--command=DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


@pytest.fixture
async def filled(records: Records, database_url: Callable[[str], URL]) -> Records:
    """The test data, plus rows in the tables that it leaves empty and one merged item."""
    await seed(database_url("app_migrator"), Environment.TEST)
    case, item = await records.case(), await records.item()
    await records.merge(await records.item(), item)
    await records.reservation(item, case)
    await records.summary(case)
    note = {"case_id": case, "author_id": await records.user(), "client_note_id": uuid.uuid4()}
    await records.insert("internal_notes", {**note, "content": "Called the driver"})
    return records


@pytest.fixture
async def connect_to(
    database_url: Callable[[str], URL],
) -> AsyncIterator[ConnectTo]:
    """Open connections to another database than the usual test database."""
    opened: list[Connection] = []

    async def open_as(role: str, name: str) -> Connection:
        url = database_url(role)
        connection = await asyncpg.connect(
            host=url.host, port=url.port, user=role, password=str(url.password), database=name
        )
        opened.append(connection)
        return connection

    yield open_as

    for connection in opened:
        await connection.close()


async def test_restored_copy_is_the_same_and_the_backend_runs_on_it(
    filled: Records,
    web_settings: WebSettings,
    admin_settings: AdminSettings,
    database_url: Callable[[str], URL],
    connect_to: ConnectTo,
    copy_name: str,
    tmp_path: Path,
) -> None:
    original = await connect_to("postgres", web_settings.db_name)
    before = await describe(original)

    backup = await asyncio.to_thread(back_up, web_settings.db_name, tmp_path)
    await asyncio.to_thread(restore, backup, copy_name)

    copy = await connect_to("postgres", copy_name)
    after = await describe(copy)
    for name, facts in before.items():
        assert facts, f"nothing to compare: {name}"
        assert after[name] == facts, name

    assert await find_problems(database_url("app_readonly").set(database=copy_name)) == []
    current = await original.fetchval("SELECT version_num FROM alembic_version")
    assert await schema_version(admin_settings, copy_name) == current

    # Rights that look the same must also work the same.
    web = await connect_to("app_user", copy_name)
    with pytest.raises(asyncpg.InsufficientPrivilegeError):
        await web.execute("DELETE FROM case_events")
    with pytest.raises(asyncpg.InsufficientPrivilegeError):
        await web.execute("SELECT password_hash FROM users")

    app = create_app(web_settings.model_copy(update={"db_name": copy_name}))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client,
    ):
        assert (await client.get("/api/health")).status_code == 200


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no such file modes")
async def test_only_the_owner_can_read_a_backup(
    filled: Records, web_settings: WebSettings, tmp_path: Path
) -> None:
    folder = tmp_path / "backups"
    backup = await asyncio.to_thread(back_up, web_settings.db_name, folder)

    assert stat.S_IMODE(backup.stat().st_mode) == 0o600
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700


@pytest.mark.parametrize("database", ["no_such_database", "postgres"])
def test_failed_backup_leaves_no_file(database: str, tmp_path: Path) -> None:
    """Otherwise somebody might rely on it."""
    with pytest.raises(ContainerError):
        back_up(database, tmp_path)

    assert list(tmp_path.iterdir()) == []


def test_restore_never_touches_an_existing_database(
    web_settings: WebSettings, tmp_path: Path
) -> None:
    backup = tmp_path / "any.dump"
    backup.write_bytes(b"PGDMP")

    with pytest.raises(RestoreError, match="already exists"):
        restore(backup, web_settings.db_name)


@pytest.mark.parametrize("name", ['x"; DROP DATABASE postgres; --', "Copy", "", "-x", "a" * 64])
def test_restore_refuses_unsafe_names(name: str, tmp_path: Path) -> None:
    with pytest.raises(RestoreError, match="Name the new database"):
        restore(tmp_path / "any.dump", name)


async def test_damaged_backup_leaves_no_database(
    filled: Records, web_settings: WebSettings, copy_name: str, tmp_path: Path
) -> None:
    backup = await asyncio.to_thread(back_up, web_settings.db_name, tmp_path)
    content = await asyncio.to_thread(backup.read_bytes)
    await asyncio.to_thread(backup.write_bytes, content[: len(content) * 2 // 3])

    with pytest.raises(ContainerError):
        await asyncio.to_thread(restore, backup, copy_name)

    names = await asyncio.to_thread(psql, "postgres", "--command=SELECT datname FROM pg_database")
    assert copy_name not in names.split()


def test_missing_file_is_refused(copy_name: str, tmp_path: Path) -> None:
    with pytest.raises(RestoreError, match="There is no file"):
        restore(tmp_path / "missing.dump", copy_name)


def test_commands_refuse_a_database_on_another_server(web_settings: WebSettings) -> None:
    """The container on this machine would be the wrong database."""
    check_uses_container(web_settings)

    with pytest.raises(ContainerError, match=r"db\.example\.com"):
        check_uses_container(web_settings.model_copy(update={"db_host": "db.example.com"}))
