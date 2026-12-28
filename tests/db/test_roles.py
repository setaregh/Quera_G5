"""Each database role can do what it needs, and nothing more."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import TYPE_CHECKING

import asyncpg
import pytest

from app.core.config import load_web_settings

if TYPE_CHECKING:
    from tests.db.connections import Connect

DENIED = asyncpg.InsufficientPrivilegeError


async def test_roles_have_no_special_powers(connect: Connect) -> None:
    postgres = await connect("postgres")

    rows = await postgres.fetch(
        """
        SELECT rolname, rolcanlogin,
               rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls AS special
          FROM pg_roles WHERE rolname LIKE 'app\\_%' ORDER BY rolname
        """
    )

    assert [tuple(row) for row in rows] == [
        ("app_migrator", True, False),
        ("app_provisioner", False, False),
        ("app_readonly", True, False),
        ("app_user", True, False),
    ]


async def test_no_role_can_become_another(connect: Connect) -> None:
    postgres = await connect("postgres")

    memberships = await postgres.fetchval(
        "SELECT count(*) FROM pg_auth_members WHERE member::regrole::text LIKE 'app\\_%'"
    )
    assert memberships == 0

    app_user = await connect("app_user")
    for statement in ("SET ROLE app_migrator", "SET ROLE app_provisioner"):
        with pytest.raises(DENIED):
            await app_user.execute(statement)


async def test_every_role_has_a_limit_and_all_fit_in_the_server(connect: Connect) -> None:
    postgres = await connect("postgres")

    limits = await postgres.fetch("SELECT rolconnlimit FROM pg_roles WHERE rolname LIKE 'app\\_%'")
    available = await postgres.fetchval(
        """
        SELECT current_setting('max_connections')::int
             - current_setting('superuser_reserved_connections')::int
             - current_setting('reserved_connections')::int
        """
    )

    assert all(row["rolconnlimit"] > 0 for row in limits)
    assert sum(row["rolconnlimit"] for row in limits) <= available


@pytest.mark.parametrize(
    ("role", "setting"),
    [
        ("app_user", "lock_timeout"),
        ("app_user", "statement_timeout"),
        ("app_user", "idle_in_transaction_session_timeout"),
        ("app_user", "transaction_timeout"),
        ("app_migrator", "lock_timeout"),
        ("app_readonly", "default_transaction_read_only"),
    ],
)
async def test_limits_apply_on_login(connect: Connect, role: str, setting: str) -> None:
    connection = await connect(role)

    assert await connection.fetchval("SELECT current_setting($1)", setting) not in ("0", "off")


async def test_server_log_leaves_out_row_contents(connect: Connect) -> None:
    connection = await connect("app_user")

    assert await connection.fetchval("SELECT current_setting('log_error_verbosity')") == "terse"


async def test_public_has_no_rights(connect: Connect) -> None:
    postgres = await connect("postgres")

    # In an access list, an entry that starts with "=" belongs to PUBLIC, meaning every role.
    public_entries = await postgres.fetchval(
        """
        SELECT count(*)
          FROM (SELECT unnest(coalesce(datacl, acldefault('d', datdba)))::text AS entry
                  FROM pg_database
                 WHERE datname IN (current_database(), $1)
                UNION ALL
                SELECT unnest(coalesce(nspacl, acldefault('n', nspowner)))::text
                  FROM pg_namespace WHERE nspname = 'public') AS rights
         WHERE entry LIKE '=%'
        """,
        load_web_settings().db_name,
    )
    assert public_entries == 0


@pytest.fixture
async def objects_from_a_migration(connect: Connect) -> AsyncIterator[None]:
    """Create one of each object as a future migration would, without granting anything."""
    migrator = await connect("app_migrator")
    drop = """
        DROP TABLE IF EXISTS probe;
        DROP SEQUENCE IF EXISTS probe_seq;
        DROP FUNCTION IF EXISTS probe_function();
    """
    await migrator.execute(drop)
    await migrator.execute(
        """
        CREATE TABLE probe (id uuid PRIMARY KEY DEFAULT uuidv7(), note text);
        CREATE SEQUENCE probe_seq;
        CREATE FUNCTION probe_function() RETURNS int LANGUAGE sql AS 'SELECT 1';
        """
    )
    yield
    await migrator.execute(drop)


ALLOWED_BY_DEFAULT = [
    ("app_user", "INSERT INTO probe (note) VALUES ('x') RETURNING id"),
    ("app_user", "SELECT * FROM probe"),
    ("app_user", "SELECT nextval('probe_seq')"),
    ("app_readonly", "SELECT * FROM probe"),
]

DENIED_BY_DEFAULT = [
    ("app_user", "UPDATE probe SET note = 'y'"),
    ("app_user", "DELETE FROM probe"),
    ("app_user", "TRUNCATE probe"),
    ("app_user", "DROP TABLE probe"),
    ("app_user", "ALTER TABLE probe ADD COLUMN extra int"),
    ("app_user", "CREATE TABLE mine (id int)"),
    ("app_user", "CREATE TEMP TABLE mine (id int)"),
    ("app_user", "SELECT setval('probe_seq', 1)"),
    ("app_user", "SELECT probe_function()"),
    ("app_readonly", "SELECT nextval('probe_seq')"),
]


@pytest.mark.usefixtures("objects_from_a_migration")
@pytest.mark.parametrize(("role", "statement"), ALLOWED_BY_DEFAULT)
async def test_new_objects_allow(connect: Connect, role: str, statement: str) -> None:
    connection = await connect(role)

    await connection.execute(statement)


@pytest.mark.usefixtures("objects_from_a_migration")
@pytest.mark.parametrize(("role", "statement"), DENIED_BY_DEFAULT)
async def test_new_objects_deny(connect: Connect, role: str, statement: str) -> None:
    connection = await connect(role)

    with pytest.raises(DENIED):
        await connection.execute(statement)


@pytest.mark.usefixtures("objects_from_a_migration")
async def test_readonly_role_lacks_the_right_to_write(connect: Connect) -> None:
    """The read-only setting is a convenience that any session can switch off."""
    connection = await connect("app_readonly")
    await connection.execute("SET default_transaction_read_only = off")

    with pytest.raises(DENIED):
        await connection.execute("INSERT INTO probe (note) VALUES ('x')")
