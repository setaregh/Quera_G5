"""Looks for problems in the stored data that PostgreSQL itself does not prevent.

    uv run python -m scripts.check_integrity [database]

Changes nothing. Prints only IDs, and exits with 1 if it finds something. Run it after restoring a
backup, and whenever the data looks wrong.
"""

import argparse
import asyncio
from dataclasses import dataclass

import asyncpg
from sqlalchemy import URL

from app.core.admin_settings import load_admin_settings
from app.core.config import ConfigurationError

EXAMPLES_SHOWN = 5


class CheckFailedError(Exception):
    """The check could not run, so nothing is known about the data."""


@dataclass(frozen=True)
class Check:
    problem: str
    query: str


@dataclass(frozen=True)
class Finding:
    problem: str
    ids: list[str]


CHECKS = (
    # One click can cause several events, such as delivered and closed. One message is enough.
    Check(
        "Event that the passenger was never told about",
        """
        SELECT event.id FROM case_events AS event
         WHERE event.event_type IN ('reserved', 'reservation_cancelled', 'delivered', 'closed')
           AND NOT EXISTS (
               SELECT 1 FROM case_events AS same_click
                 JOIN messages ON messages.event_id = same_click.id
                WHERE same_click.actor_id = event.actor_id
                  AND same_click.client_action_id = event.client_action_id)
        """,
    ),
    Check(
        "Closed case that still holds an item",
        """
        SELECT cases.id FROM cases
          JOIN reservations ON reservations.case_id = cases.id
         WHERE cases.status = 'closed' AND reservations.status = 'active'
        """,
    ),
    Check(
        "Case closed as delivered, although nothing was delivered",
        """
        SELECT cases.id FROM cases
         WHERE cases.close_outcome = 'delivered'
           AND NOT EXISTS (
               SELECT 1 FROM reservations
                WHERE reservations.case_id = cases.id AND reservations.status = 'delivered')
        """,
    ),
    # The backend ends these within 25 seconds, so a minute means that no backend is doing it.
    Check(
        "AI run without a worker that nothing has ended",
        """
        SELECT id FROM model_runs
         WHERE status = 'running' AND lease_expires_at < clock_timestamp() - interval '1 minute'
        """,
    ),
    Check(
        "Complete reply whose AI run did not succeed",
        """
        SELECT messages.id FROM messages
          LEFT JOIN model_runs ON model_runs.message_id = messages.id
         WHERE messages.sender_type = 'assistant' AND messages.status = 'complete'
           AND model_runs.status IS DISTINCT FROM 'succeeded'
        """,
    ),
    Check(
        "Case assigned to someone who is not an operator",
        """
        SELECT cases.id FROM cases
          JOIN users ON users.id = cases.assigned_operator_id
         WHERE users.role <> 'operator'
        """,
    ),
    Check(
        "Trip of someone who is not a passenger",
        """
        SELECT trips.id FROM trips
          JOIN users ON users.id = trips.passenger_id
         WHERE users.role <> 'passenger'
        """,
    ),
)


async def find_problems(url: URL) -> list[Finding]:
    """Run every check on the same moment of the database."""
    try:
        connection = await asyncpg.connect(
            host=url.host,
            port=url.port,
            database=url.database,
            user=url.username,
            password=str(url.password),
            timeout=5,
        )
    except (OSError, asyncpg.PostgresError) as error:
        raise CheckFailedError(
            f'Cannot connect to the database "{url.database}" ({type(error).__name__}).'
        ) from None
    try:
        async with connection.transaction(isolation="repeatable_read", readonly=True):
            findings = [
                Finding(check.problem, [str(row[0]) for row in await connection.fetch(check.query)])
                for check in CHECKS
            ]
    except asyncpg.UndefinedTableError:
        raise CheckFailedError(
            f'The database "{url.database}" has no tables. Run: uv run alembic upgrade head'
        ) from None
    finally:
        await connection.close()
    return [finding for finding in findings if finding.ids]


def report(database: str, findings: list[Finding]) -> str:
    if not findings:
        return f'No problems found in "{database}" ({len(CHECKS)} checks).'
    lines = [f'Problems in "{database}":']
    for finding in findings:
        lines.append(f"- {finding.problem}: {len(finding.ids)}")
        lines.extend(f"    {row_id}" for row_id in finding.ids[:EXAMPLES_SHOWN])
        if len(finding.ids) > EXAMPLES_SHOWN:
            lines.append(f"    and {len(finding.ids) - EXAMPLES_SHOWN} more")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Look for problems in the stored data.")
    parser.add_argument("database", nargs="?", help="default: DB_NAME from .env")
    arguments = parser.parse_args()
    try:
        url = load_admin_settings().readonly_url(arguments.database)
        findings = asyncio.run(find_problems(url))
    except (ConfigurationError, CheckFailedError) as error:
        raise SystemExit(str(error)) from None
    print(report(str(url.database), findings))
    if findings:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
