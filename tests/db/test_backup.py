"""A restored copy has the same data, rules and rights, and the backend runs on it."""

from __future__ import annotations

import asyncio
import shutil
import stat
import sys
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING

import asyncpg
import pytest

from app.core.cli import CommandError
from app.db.base import Base
from app.main import create_app
from migrations.seed import seed
from scripts.backup import back_up
from scripts.check_integrity import check
from scripts.container import DatabaseContainer
from scripts.restore import restore
from tests.db.catalog import BEHAVIOUR_AND_RIGHTS, SCHEMA, read
from tests.db.records import Records
from tests.web import running

if TYPE_CHECKING:
    from app.core.admin_settings import AdminSettings
    from app.core.config import WebSettings
    from tests.db.catalog import Facts
    from tests.db.connections import Connect, Connection


async def describe(connection: Connection) -> Facts:
    """Everything that matters about a database, including every row."""
    tables = {
        f"rows in {table}": f"SELECT t::text FROM {table} AS t"
        for table in [*Base.metadata.tables, "alembic_version"]
    }
    return await read(connection, SCHEMA | BEHAVIOUR_AND_RIGHTS | tables)


def files_in(folder: Path) -> list[Path]:
    return list(folder.iterdir())


@pytest.fixture(autouse=True)
def container(admin_settings: AdminSettings) -> DatabaseContainer:
    if not admin_settings.database_is_local or shutil.which("docker") is None:
        pytest.skip("needs Docker and the database container on this machine")
    return DatabaseContainer(admin_settings)


@pytest.fixture
def copy(admin_settings: AdminSettings, container: DatabaseContainer) -> Iterator[AdminSettings]:
    """Settings for a database that does not exist yet, and is removed after the test."""
    name = f"{admin_settings.db_name}_copy"
    assert name.endswith("_test_copy")
    drop = f'--command=DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'
    container.psql("postgres", drop)
    yield admin_settings.for_database(name)
    container.psql("postgres", drop)


@pytest.fixture
async def filled(records: Records, admin_settings: AdminSettings) -> Records:
    """The test data, plus rows in the tables that it leaves empty and one merged item."""
    await seed(admin_settings)
    case, item = await records.case(), await records.item()
    await records.merge(await records.item(), item)
    await records.reservation(item, case)
    await records.run(summary_id=await records.summary(case))
    note = {"case_id": case, "author_id": await records.user(), "client_note_id": uuid.uuid4()}
    await records.insert("internal_notes", {**note, "content": "Called the driver"})
    login = {"user_id": await records.user(), "expires_at": datetime.now(UTC) + timedelta(hours=1)}
    await records.insert("login_sessions", login)
    return records


@pytest.mark.usefixtures("filled")
async def test_restored_copy_is_the_same_and_the_backend_runs_on_it(
    admin_settings: AdminSettings,
    web_settings: WebSettings,
    copy: AdminSettings,
    connect: Connect,
    tmp_path: Path,
) -> None:
    before = await describe(await connect("postgres"))

    backup = await asyncio.to_thread(back_up, admin_settings, tmp_path)
    await asyncio.to_thread(restore, copy, backup)

    after = await describe(await connect("postgres", copy.db_name))
    for name, facts in before.items():
        assert facts, f"nothing to compare: {name}"
        assert after[name] == facts, name
    assert await check(copy) == []

    # Rights that look the same must also work the same.
    web = await connect("app_user", copy.db_name)
    with pytest.raises(asyncpg.InsufficientPrivilegeError):
        await web.execute("DELETE FROM case_events")
    with pytest.raises(asyncpg.InsufficientPrivilegeError):
        await web.execute("SELECT password_hash FROM users")

    async with running(create_app(web_settings.for_database(copy.db_name))) as client:
        assert (await client.get("/api/health")).status_code == 200


@pytest.mark.usefixtures("filled")
@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no such file modes")
async def test_only_the_owner_can_read_a_backup(
    admin_settings: AdminSettings, tmp_path: Path
) -> None:
    folder = tmp_path / "backups"
    backup = await asyncio.to_thread(back_up, admin_settings, folder)

    assert stat.S_IMODE(backup.stat().st_mode) == 0o600
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700


@pytest.mark.parametrize("database", ["no_such_database", "postgres"])
def test_failed_backup_leaves_no_file(
    admin_settings: AdminSettings, database: str, tmp_path: Path
) -> None:
    """Otherwise somebody might rely on it."""
    with pytest.raises(CommandError):
        back_up(admin_settings.for_database(database), tmp_path)

    assert files_in(tmp_path) == []


@pytest.mark.usefixtures("filled")
async def test_interrupted_backup_leaves_no_file(
    admin_settings: AdminSettings, connect: Connect, tmp_path: Path
) -> None:
    """pg_dump starts, but may not read one of the tables."""
    owner = await connect("app_migrator")
    await owner.execute("REVOKE SELECT ON messages FROM app_readonly")
    try:
        with pytest.raises(CommandError, match="pg_dump failed"):
            await asyncio.to_thread(back_up, admin_settings, tmp_path)
    finally:
        await owner.execute("GRANT SELECT ON messages TO app_readonly")

    assert files_in(tmp_path) == []


def test_restore_never_touches_an_existing_database(
    admin_settings: AdminSettings, tmp_path: Path
) -> None:
    backup = tmp_path / "any.dump"
    backup.write_bytes(b"PGDMP")

    with pytest.raises(CommandError, match="already exists"):
        restore(admin_settings, backup)


@pytest.mark.parametrize("name", ['x"; DROP DATABASE postgres; --', "Copy", "", "-x", "a" * 64])
def test_restore_refuses_unsafe_names(
    admin_settings: AdminSettings, name: str, tmp_path: Path
) -> None:
    with pytest.raises(CommandError, match="Name the new database"):
        restore(admin_settings.for_database(name), tmp_path / "any.dump")


@pytest.mark.usefixtures("filled")
async def test_damaged_backup_leaves_no_database(
    admin_settings: AdminSettings,
    copy: AdminSettings,
    container: DatabaseContainer,
    tmp_path: Path,
) -> None:
    backup = await asyncio.to_thread(back_up, admin_settings, tmp_path)
    content = await asyncio.to_thread(backup.read_bytes)
    await asyncio.to_thread(backup.write_bytes, content[: len(content) * 2 // 3])

    with pytest.raises(CommandError, match="pg_restore failed"):
        await asyncio.to_thread(restore, copy, backup)

    list_databases = "--command=SELECT datname FROM pg_database"
    names = await asyncio.to_thread(container.psql, "postgres", list_databases)
    assert copy.db_name not in names.split()


def test_missing_file_is_refused(copy: AdminSettings, tmp_path: Path) -> None:
    with pytest.raises(CommandError, match="There is no file"):
        restore(copy, tmp_path / "missing.dump")


def test_commands_refuse_a_database_on_another_server(admin_settings: AdminSettings) -> None:
    """The container on this machine would be the wrong database."""
    with pytest.raises(CommandError, match=r"db\.example\.com"):
        DatabaseContainer(admin_settings.model_copy(update={"db_host": "db.example.com"}))
