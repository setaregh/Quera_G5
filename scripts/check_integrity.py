"""Looks for problems in the stored data that PostgreSQL itself does not prevent.

    uv run python -m scripts.check_integrity [database]

Changes nothing. Prints only IDs, and exits with 1 if it finds something. Run it after restoring a
backup, and whenever the data looks wrong.
"""

import argparse
import asyncio
import uuid
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import ColumnElement, Select, exists, func, select
from sqlalchemy.ext.asyncio import AsyncConnection
from sqlalchemy.orm import aliased

from app.core.admin_settings import AdminSettings, load_admin_settings
from app.core.cli import run_command
from app.db.connection import connect
from app.db.enums import (
    CaseStatus,
    CloseOutcome,
    MessageStatus,
    ReservationStatus,
    RunStatus,
    SenderType,
    SummaryStatus,
    UserRole,
)
from app.db.history import TOLD_TO_PASSENGER
from app.db.schema import current_revision
from app.models import Case, CaseEvent, Message, ModelRun, Reservation, Summary, Trip, User

EXAMPLES_SHOWN = 5


@dataclass(frozen=True)
class Finding:
    problem: str
    ids: list[str]


def has_run(status: RunStatus, *of: ColumnElement[bool]) -> ColumnElement[bool]:
    return exists().where(ModelRun.status == status, *of)


same_click = aliased(CaseEvent)

CHECKS: dict[str, Select[tuple[uuid.UUID]]] = {
    "Event that the passenger was never told about": select(CaseEvent.id).where(
        CaseEvent.event_type.in_(TOLD_TO_PASSENGER),
        ~exists().where(
            same_click.actor_id == CaseEvent.actor_id,
            same_click.client_action_id == CaseEvent.client_action_id,
            Message.event_id == same_click.id,
        ),
    ),
    "Closed case that still holds an item": select(Case.id).where(
        Case.status == CaseStatus.CLOSED,
        exists().where(
            Reservation.case_id == Case.id, Reservation.status == ReservationStatus.ACTIVE
        ),
    ),
    "Case closed as delivered, although nothing was delivered": select(Case.id).where(
        Case.close_outcome == CloseOutcome.DELIVERED,
        ~exists().where(
            Reservation.case_id == Case.id, Reservation.status == ReservationStatus.DELIVERED
        ),
    ),
    # Every backend process ends these, so one that is a minute old means that none is running.
    "AI run without a worker that nothing has ended": select(ModelRun.id).where(
        ModelRun.status == RunStatus.RUNNING,
        ModelRun.lease_expires_at < func.clock_timestamp() - timedelta(minutes=1),
    ),
    "Reply that waits for an AI run that has ended": select(Message.id).where(
        Message.status == MessageStatus.STREAMING,
        ~has_run(RunStatus.RUNNING, ModelRun.message_id == Message.id),
    ),
    "Summary that waits for an AI run that has ended": select(Summary.id).where(
        Summary.status == SummaryStatus.GENERATING,
        ~has_run(RunStatus.RUNNING, ModelRun.summary_id == Summary.id),
    ),
    "Complete reply whose AI run did not succeed": select(Message.id).where(
        Message.sender_type == SenderType.ASSISTANT,
        Message.status == MessageStatus.COMPLETE,
        ~has_run(RunStatus.SUCCEEDED, ModelRun.message_id == Message.id),
    ),
    "Case assigned to someone who is not an operator": select(Case.id)
    .join(User, User.id == Case.assigned_operator_id)
    .where(User.role != UserRole.OPERATOR),
    "Trip of someone who is not a passenger": select(Trip.id)
    .join(User, User.id == Trip.passenger_id)
    .where(User.role != UserRole.PASSENGER),
}


async def find_problems(connection: AsyncConnection) -> list[Finding]:
    """Run every check on the same moment of the database."""
    await connection.execution_options(isolation_level="REPEATABLE READ", postgresql_readonly=True)
    await current_revision(connection)
    findings = [
        Finding(problem, [str(row_id) for row_id in await connection.scalars(query)])
        for problem, query in CHECKS.items()
    ]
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


async def check(settings: AdminSettings) -> list[Finding]:
    async with connect(settings.readonly_url()) as connection:
        return await find_problems(connection)


def main() -> None:
    parser = argparse.ArgumentParser(description="Look for problems in the stored data.")
    parser.add_argument("database", nargs="?", help="default: DB_NAME from .env")
    arguments = parser.parse_args()

    settings = load_admin_settings()
    if arguments.database:
        settings = settings.for_database(arguments.database)
    findings = asyncio.run(check(settings))
    print(report(settings.db_name, findings))
    if findings:
        raise SystemExit(1)


if __name__ == "__main__":
    run_command(main)
