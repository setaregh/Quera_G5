"""Each database role can do what it needs, and nothing more."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import TYPE_CHECKING

import asyncpg
import pytest

if TYPE_CHECKING:
    from tests.db.conftest import Connect

DENIED = asyncpg.InsufficientPrivilegeError


async def test_roles_have_no_special_powers(connect: Connect) -> None:
    postgres = await connect("postgres")

    rows = await postgres.fetch(
        """
        SELECT rolname, rolcanlogin, rolconnlimit,
               rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls AS special
          FROM pg_roles WHERE rolname LIKE 'app\\_%' ORDER BY rolname
        """
    )

    assert [tuple(row) for row in rows] == [
        ("app_migrator", True, 5, False),
        ("app_provisioner", False, 2, False),
        ("app_readonly", True, 5, False),
        ("app_user", True, 45, False),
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


async def test_all_role_limits_fit_in_the_server(connect: Connect) -> None:
    postgres = await connect("postgres")

    wanted = await postgres.fetchval(
        "SELECT sum(rolconnlimit) FROM pg_roles WHERE rolname LIKE 'app\\_%'"
    )
    available = await postgres.fetchval(
        """
        SELECT current_setting('max_connections')::int
             - current_setting('superuser_reserved_connections')::int
             - current_setting('reserved_connections')::int
        """
    )

    assert wanted <= available


async def test_provisioner_cannot_log_in(connect: Connect) -> None:
    with pytest.raises(asyncpg.InvalidAuthorizationSpecificationError):
        await connect("app_provisioner")


@pytest.mark.parametrize(
    ("role", "setting", "expected"),
    [
        ("app_user", "lock_timeout", "5s"),
        ("app_user", "statement_timeout", "15s"),
        ("app_user", "idle_in_transaction_session_timeout", "10s"),
        ("app_user", "transaction_timeout", "30s"),
        ("app_migrator", "lock_timeout", "5s"),
        ("app_readonly", "default_transaction_read_only", "on"),
        # Row contents must stay out of the server log
        ("app_user", "log_error_verbosity", "terse"),
    ],
)
async def test_limits_apply_on_login(
    connect: Connect, role: str, setting: str, expected: str
) -> None:
    connection = await connect(role)

    assert await connection.fetchval("SELECT current_setting($1)", setting) == expected


async def test_public_has_no_rights(connect: Connect) -> None:
    postgres = await connect("postgres")

    # In an access list, an entry that starts with "=" belongs to PUBLIC, meaning every role.
    public_entries = await postgres.fetchval(
        """
        SELECT count(*)
          FROM (SELECT unnest(datacl)::text AS entry FROM pg_database
                 WHERE datname IN (current_database(), replace(current_database(), '_test', ''))
                UNION ALL
                SELECT unnest(nspacl)::text FROM pg_namespace WHERE nspname = 'public') AS rights
         WHERE entry LIKE '=%'
        """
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
