"""Reads the schema of a database from PostgreSQL's own tables."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tests.db.connections import Connection

type Facts = dict[str, set[tuple[object, ...]]]

SCHEMA = {
    "columns": """
        SELECT attrelid::regclass::text, attname, format_type(atttypid, atttypmod), attnotnull,
               attgenerated::text, pg_get_expr(adbin, adrelid)
          FROM pg_attribute JOIN pg_class ON pg_class.oid = attrelid
          LEFT JOIN pg_attrdef ON adrelid = attrelid AND adnum = attnum
         WHERE relnamespace = 'public'::regnamespace AND relkind = 'r'
           AND attnum > 0 AND NOT attisdropped""",
    "constraints": """
        SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid) FROM pg_constraint
         WHERE connamespace = 'public'::regnamespace AND conrelid <> 0""",
    "indexes": "SELECT tablename, indexname, indexdef FROM pg_indexes WHERE schemaname = 'public'",
    "sequences": """
        SELECT sequencename, start_value FROM pg_sequences WHERE schemaname = 'public'""",
}

BEHAVIOUR_AND_RIGHTS = {
    "triggers": "SELECT tgname, pg_get_triggerdef(oid) FROM pg_trigger WHERE NOT tgisinternal",
    "functions": """
        SELECT proname, pg_get_functiondef(oid), proowner::regrole::text, proacl::text
          FROM pg_proc WHERE pronamespace = 'public'::regnamespace""",
    "column rights": """
        SELECT attrelid::regclass::text, attname, attacl::text
          FROM pg_attribute JOIN pg_class ON pg_class.oid = attrelid
         WHERE relnamespace = 'public'::regnamespace AND attacl IS NOT NULL""",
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
    "last numbers": """
        SELECT sequencename, last_value FROM pg_sequences WHERE schemaname = 'public'""",
}


async def read(connection: Connection, queries: dict[str, str]) -> Facts:
    return {
        name: {tuple(row) for row in await connection.fetch(query)}
        for name, query in queries.items()
    }


async def find_rules(connection: Connection) -> set[str]:
    """The name of every rule that a write can break.

    Leaves out the unique constraints that exist only so that a foreign key can point at two
    columns. The primary key already makes them impossible to break.
    """
    rows = await connection.fetch(
        """
        SELECT conname AS name FROM pg_constraint AS c
         WHERE connamespace = 'public'::regnamespace AND conrelid <> 0
           AND (contype = 'c' OR (contype = 'f' AND cardinality(conkey) > 1)
                OR (contype = 'u' AND NOT EXISTS (
                    SELECT 1 FROM pg_constraint AS key
                     WHERE key.conrelid = c.conrelid AND key.contype = 'p'
                       AND key.conkey <@ c.conkey)))
        UNION
        SELECT i.indexrelid::regclass::text FROM pg_index AS i
          JOIN pg_class AS c ON c.oid = i.indexrelid
         WHERE c.relnamespace = 'public'::regnamespace AND i.indisunique
           AND NOT EXISTS (SELECT 1 FROM pg_constraint
                            WHERE conindid = i.indexrelid AND contype IN ('p', 'u'))
        UNION
        SELECT tgname FROM pg_trigger WHERE NOT tgisinternal
        """
    )
    return {row["name"] for row in rows}
