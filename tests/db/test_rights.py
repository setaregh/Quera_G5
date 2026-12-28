"""Every right in the database is written down here. Anything more or less is a failure.

A migration that adds a table or column must also update this file, so nobody gains a right by
accident.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import asyncpg
import pytest

from tests.db.records import Records

if TYPE_CHECKING:
    from tests.db.conftest import Connect, Connection

DENIED = asyncpg.InsufficientPrivilegeError
APP_ROLES = ("app_user", "app_provisioner", "app_readonly")

type Rights = dict[str, frozenset[str]]


def columns(names: str) -> frozenset[str]:
    return frozenset(names.split())


ALL = columns("*")


def all_except(names: str) -> frozenset[str]:
    return ALL | {f"-{name}" for name in names.split()}


# What each role may read, add and change. A table that is not listed gives the role nothing.
EXPECTED: dict[str, dict[str, Rights]] = {
    "app_user": {
        "users": {"SELECT": all_except("password_hash")},
        "vehicles": {"SELECT": ALL, "INSERT": ALL},
        "trips": {"SELECT": ALL},
        "cases": {
            "SELECT": ALL,
            "INSERT": ALL,
            "UPDATE": all_except("id tracking_code trip_id created_at"),
        },
        "found_items": {
            "SELECT": ALL,
            "INSERT": ALL,
            "UPDATE": columns("merged_into_id merged_at merged_by_id version updated_at"),
        },
        "driver_reports": {
            "SELECT": all_except("private_mark"),
            "INSERT": ALL,
            "UPDATE": columns(
                "item_id vehicle_id item_type description found_place found_at private_mark "
                "updated_at"
            ),
        },
        "reservations": {
            "SELECT": ALL,
            "INSERT": ALL,
            "UPDATE": columns("status cancel_reason ended_by_id ended_at"),
        },
        "case_events": {"SELECT": ALL, "INSERT": all_except("id created_at")},
        "messages": {
            "SELECT": ALL,
            "INSERT": all_except("id created_at updated_at"),
            "UPDATE": columns("content status updated_at"),
        },
        "internal_notes": {"SELECT": ALL, "INSERT": ALL},
        "summaries": {
            "SELECT": ALL,
            "INSERT": ALL,
            "UPDATE": all_except("id case_id last_message_id created_at"),
        },
        "model_runs": {
            "SELECT": ALL,
            "INSERT": all_except("id status fencing_token created_at"),
            "UPDATE": all_except("id summary_id message_id worker_id fencing_token created_at"),
        },
        "alembic_version": {"SELECT": ALL},
    },
    "app_provisioner": {
        "users": {
            "SELECT": all_except("password_hash"),
            "INSERT": columns("username password_hash full_name role is_active"),
            "UPDATE": columns("password_hash full_name is_active updated_at"),
        },
        "trips": {
            "SELECT": all_except("origin destination"),
            "INSERT": ALL,
            "UPDATE": columns("origin destination started_at ended_at vehicle_id"),
        },
        "vehicles": {
            "SELECT": ALL,
            "INSERT": ALL,
            "UPDATE": columns("plate model color driver_name updated_at"),
        },
    },
}

EXPECTED_FUNCTIONS = {
    ("app_user", "get_login_credentials(text)"),
    ("app_user", "get_private_marks(uuid,uuid)"),
}

EXPECTED_TRIGGERS = {
    "messages": {
        "tr_messages_final_is_immutable",
        "tr_messages_reply_starts_streaming",
        "tr_messages_text_only_grows",
    },
    "model_runs": {
        "tr_model_runs_ended_is_final",
        "tr_model_runs_expired_lease_is_lost",
        "tr_model_runs_live_lease_is_kept",
    },
    "reservations": {"tr_reservations_ended_is_final"},
}

# These exist so that a foreign key can point at two columns. The primary key already makes them
# impossible to break.
KEY_TARGETS = {
    "uq_case_events_id_case",
    "uq_found_items_id_is_merged",
    "uq_messages_id_case",
    "uq_reservations_id_case",
}


def resolve(names: frozenset[str], table_columns: frozenset[str]) -> frozenset[str]:
    """Turn ``ALL`` and ``all_except`` into real column names."""
    if "*" not in names:
        return names
    left_out = {name.removeprefix("-") for name in names if name.startswith("-")}
    assert left_out <= table_columns, f"unknown columns: {left_out - table_columns}"
    return table_columns - left_out


@pytest.mark.usefixtures("migrated_database")
@pytest.mark.parametrize("role", APP_ROLES)
async def test_column_rights_are_exactly_as_listed(connect: Connect, role: str) -> None:
    owner = await connect("app_migrator")
    rows = await owner.fetch(
        """
        SELECT c.relname AS table_name, a.attname AS column_name, wanted.name AS right_name,
               has_column_privilege($1, c.oid, a.attnum, wanted.name) AS granted
          FROM pg_class AS c
          JOIN pg_attribute AS a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
         CROSS JOIN (VALUES ('SELECT'), ('INSERT'), ('UPDATE')) AS wanted (name)
         WHERE c.relnamespace = 'public'::regnamespace AND c.relkind = 'r'
        """,
        role,
    )
    all_columns: dict[str, set[str]] = {}
    actual: set[tuple[str, str, str]] = set()
    for row in rows:
        all_columns.setdefault(row["table_name"], set()).add(row["column_name"])
        if row["granted"]:
            actual.add((row["table_name"], row["right_name"], row["column_name"]))

    listed = (
        {table: {"SELECT": ALL} for table in all_columns}
        if role == "app_readonly"
        else EXPECTED[role]
    )
    expected = {
        (table, right, column)
        for table, rights in listed.items()
        for right, names in rights.items()
        for column in resolve(names, frozenset(all_columns[table]))
    }

    assert actual - expected == set(), "rights that nobody wrote down"
    assert expected - actual == set(), "rights that are missing"


@pytest.mark.usefixtures("migrated_database")
@pytest.mark.parametrize("right", ["DELETE", "TRUNCATE", "REFERENCES", "TRIGGER", "MAINTAIN"])
async def test_no_role_may_delete_or_alter(connect: Connect, right: str) -> None:
    owner = await connect("app_migrator")

    granted = await owner.fetch(
        """
        SELECT role.name, c.relname
          FROM pg_class AS c CROSS JOIN unnest($1::text[]) AS role (name)
         WHERE c.relnamespace = 'public'::regnamespace AND c.relkind = 'r'
           AND has_table_privilege(role.name, c.oid, $2)
        """,
        APP_ROLES,
        right,
    )

    assert [tuple(row) for row in granted] == []


@pytest.mark.usefixtures("migrated_database")
async def test_functions_and_sequences_are_exactly_as_listed(connect: Connect) -> None:
    owner = await connect("app_migrator")

    functions = await owner.fetch(
        """
        SELECT role.name, p.oid::regprocedure::text AS function_name
          FROM pg_proc AS p CROSS JOIN unnest($1::text[]) AS role (name)
         WHERE p.pronamespace = 'public'::regnamespace
           AND has_function_privilege(role.name, p.oid, 'EXECUTE')
        """,
        APP_ROLES,
    )
    sequences = await owner.fetch(
        """
        SELECT DISTINCT role.name, wanted.name AS right_name
          FROM pg_class AS s
         CROSS JOIN unnest($1::text[]) AS role (name)
         CROSS JOIN (VALUES ('SELECT'), ('UPDATE'), ('USAGE')) AS wanted (name)
         WHERE s.relnamespace = 'public'::regnamespace AND s.relkind = 'S'
           AND has_sequence_privilege(role.name, s.oid, wanted.name)
        """,
        APP_ROLES,
    )

    assert {tuple(row) for row in functions} == EXPECTED_FUNCTIONS
    assert {tuple(row) for row in sequences} == {("app_user", "USAGE"), ("app_readonly", "SELECT")}


@pytest.mark.usefixtures("migrated_database")
async def test_triggers_are_exactly_as_listed_and_switched_on(connect: Connect) -> None:
    owner = await connect("app_migrator")
    rows = await owner.fetch(
        "SELECT tgrelid::regclass::text AS table_name, tgname, tgenabled::text AS state "
        "FROM pg_trigger WHERE NOT tgisinternal"
    )

    found: dict[str, set[str]] = {}
    for row in rows:
        found.setdefault(row["table_name"], set()).add(row["tgname"])
        assert row["state"] == "O", f"{row['tgname']} is switched off"
    assert found == EXPECTED_TRIGGERS


@pytest.mark.usefixtures("migrated_database")
async def test_deleting_a_row_never_deletes_others(connect: Connect) -> None:
    owner = await connect("app_migrator")

    cascading = await owner.fetch(
        "SELECT conname FROM pg_constraint WHERE contype = 'f' AND confdeltype NOT IN ('a', 'r')"
    )

    assert [row["conname"] for row in cascading] == []


async def find_rules(connection: Connection) -> set[str]:
    """The name of every rule in the database that a write can break."""
    rows = await connection.fetch(
        """
        SELECT conname AS name FROM pg_constraint
         WHERE connamespace = 'public'::regnamespace AND conrelid <> 0
           AND (contype IN ('c', 'u') OR (contype = 'f' AND cardinality(conkey) > 1))
        UNION
        SELECT i.indexrelid::regclass::text FROM pg_index AS i
          JOIN pg_class AS c ON c.oid = i.indexrelid
         WHERE c.relnamespace = 'public'::regnamespace AND i.indisunique AND i.indpred IS NOT NULL
        UNION
        SELECT tgname FROM pg_trigger WHERE NOT tgisinternal
        """
    )
    return {row["name"] for row in rows}


@pytest.mark.usefixtures("migrated_database")
async def test_every_rule_has_a_test(connect: Connect) -> None:
    """A new rule needs a test that breaks it and names it."""
    rules = await find_rules(await connect("app_migrator"))
    tests = "".join(
        path.read_text(encoding="utf-8") for path in Path(__file__).parent.glob("test_*_rules.py")
    )

    untested = {rule for rule in rules if f'"{rule}"' not in tests} - KEY_TARGETS

    assert untested == set()


# The same limits, tried for real


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT * FROM users",
        "SELECT password_hash FROM users",
        "SELECT id FROM users WHERE password_hash LIKE 'hash%'",
        "SELECT private_mark FROM driver_reports",
        "UPDATE driver_reports SET private_mark = 'x' RETURNING private_mark",
        "UPDATE users SET role = 'operator'",
        "UPDATE case_events SET reason = 'x'",
        "UPDATE reservations SET item_id = item_id",
        "INSERT INTO messages (case_id, seq, sender_type, content, status, created_at) "
        "SELECT id, 99, 'system', 'x', 'complete', now() FROM cases",
        "DELETE FROM messages",
        "ALTER TABLE messages DISABLE TRIGGER ALL",
        "SET session_replication_role = replica",
    ],
)
async def test_web_role_is_refused(records: Records, statement: str) -> None:
    with pytest.raises(DENIED):
        await records.web.execute(statement)


async def test_login_function_returns_one_named_account(records: Records) -> None:
    sara = await records.user(username="sara", password_hash="hash of sara")  # noqa: S106
    await records.user(username="amir")
    find = "SELECT * FROM get_login_credentials($1)"

    found = await records.web.fetch(find, "sara")

    assert [tuple(row) for row in found] == [(sara, "hash of sara", "operator", True)]
    assert await records.web.fetch(find, "nobody") == []
    assert await records.web.fetch(find, "%") == []


async def test_private_marks_are_shown_only_to_an_active_operator(records: Records) -> None:
    item, other_item = await records.item(), await records.item()
    report = await records.report(item, private_mark="blue triangle")
    await records.report(other_item, private_mark="scratch")
    find = "SELECT * FROM get_private_marks($1, $2)"

    async def seen_by(user: object) -> list[tuple[object, ...]]:
        return [tuple(row) for row in await records.web.fetch(find, item, user)]

    assert await seen_by(await records.user("operator")) == [(report, "blue triangle")]
    assert await seen_by(await records.user("passenger")) == []
    assert await seen_by(await records.user("operator", is_active=False)) == []
    assert await seen_by(None) == []


async def test_web_role_can_save_a_private_mark_without_reading_it(records: Records) -> None:
    report = await records.report(await records.item(), private_mark="blue triangle")

    assert await records.set("driver_reports", report, private_mark="red dot") == "UPDATE 1"
