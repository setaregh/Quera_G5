"""Builds valid rows, so that a test only has to state what it changes.

Rows are added with plain SQL through the web role. The rules must hold whatever code sends the
write, so these tests do not depend on the models.
"""

from __future__ import annotations

import asyncio
import itertools
import uuid
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, cast

import asyncpg
import pytest

if TYPE_CHECKING:
    from tests.db.conftest import Connection

FOUND_AT = datetime(2026, 1, 5, 20, 5, tzinfo=UTC)


@contextmanager
def refused_by(rule: str) -> Iterator[None]:
    """Expect the database to refuse a write, and to name this rule as the reason."""
    with pytest.raises(asyncpg.IntegrityConstraintViolationError) as caught:
        yield
    answered = caught.value.constraint_name
    assert answered == rule, f"refused by {answered} instead of {rule}"


class Records:
    """Adds rows as the web role. Only people, cars and trips are added as the table owner."""

    def __init__(self, web: Connection, owner: Connection) -> None:
        self.web = web
        self.owner = owner
        self._numbers = itertools.count(1)

    async def insert(
        self, table: str, values: dict[str, object], connection: Connection | None = None
    ) -> uuid.UUID:
        places = ", ".join(f"${number}" for number in range(1, len(values) + 1))
        row_id = await (connection or self.web).fetchval(
            f"INSERT INTO {table} ({', '.join(values)}) VALUES ({places}) RETURNING id",
            *values.values(),
        )
        return cast("uuid.UUID", row_id)

    async def user(self, role: str = "operator", **changes: object) -> uuid.UUID:
        name = f"user{next(self._numbers)}"
        values = {"username": name, "password_hash": f"hash of {name}", "full_name": name}
        return await self.insert("users", {**values, "role": role, **changes}, self.owner)

    async def vehicle(self, **changes: object) -> uuid.UUID:
        plate = f"plate{next(self._numbers)}"
        values = {"plate": plate, "model": "Pride", "color": "white", "driver_name": "Driver"}
        return await self.insert("vehicles", {**values, **changes}, self.owner)

    async def trip(self, **changes: object) -> uuid.UUID:
        values: dict[str, object] = {
            "origin": "Vanak",
            "destination": "Tajrish",
            "started_at": FOUND_AT - timedelta(hours=1),
            "ended_at": FOUND_AT - timedelta(minutes=30),
        }
        values["passenger_id"] = changes.pop("passenger_id", None) or await self.user("passenger")
        values["vehicle_id"] = changes.pop("vehicle_id", None) or await self.vehicle()
        return await self.insert("trips", {**values, **changes}, self.owner)

    async def case(self, **changes: object) -> uuid.UUID:
        """A case in progress, with its own passenger and operator."""
        values: dict[str, object] = {"item_type": "earbuds", "status": "in_progress"}
        in_progress = changes.get("status", "in_progress") == "in_progress"
        if in_progress and "assigned_operator_id" not in changes:
            values["assigned_operator_id"] = await self.user()
        values["trip_id"] = changes.pop("trip_id", None) or await self.trip()
        return await self.insert("cases", {**values, **changes})

    async def item(self) -> uuid.UUID:
        row_id = await self.web.fetchval("INSERT INTO found_items DEFAULT VALUES RETURNING id")
        return cast("uuid.UUID", row_id)

    async def report(self, item_id: uuid.UUID, **changes: object) -> uuid.UUID:
        values: dict[str, object] = {
            "item_id": item_id,
            "original_item_id": item_id,
            "client_report_id": uuid.uuid4(),
            "item_type": "earbuds",
            "description": "black case",
            "found_place": "under the seat",
            "found_at": FOUND_AT,
        }
        values["vehicle_id"] = changes.pop("vehicle_id", None) or await self.vehicle()
        values["created_by_id"] = changes.pop("created_by_id", None) or await self.user()
        return await self.insert("driver_reports", {**values, **changes})

    async def merge(
        self, source: uuid.UUID, target: uuid.UUID, connection: Connection | None = None
    ) -> None:
        """Move the reports and earlier merges to the target, then mark the source as merged."""
        merged_by = await self.user()
        connection = connection or self.web
        async with connection.transaction():
            await connection.execute(
                "UPDATE driver_reports SET item_id = $2 WHERE item_id = $1", source, target
            )
            await connection.execute(
                "UPDATE found_items SET merged_into_id = $2 WHERE merged_into_id = $1",
                source,
                target,
            )
            await connection.execute(
                """
                UPDATE found_items SET merged_into_id = $2, merged_at = now(), merged_by_id = $3
                 WHERE id = $1
                """,
                source,
                target,
                merged_by,
            )

    async def reservation_values(
        self, item_id: uuid.UUID, case_id: uuid.UUID | None = None
    ) -> dict[str, object]:
        """A new reservation that is not saved yet, for tests that decide when to save it."""
        return {
            "item_id": item_id,
            "case_id": case_id or await self.case(),
            "reserve_reason": "The mark matches",
            "reserved_by_id": await self.user(),
        }

    async def reservation(
        self, item_id: uuid.UUID, case_id: uuid.UUID | None = None, /, **changes: object
    ) -> uuid.UUID:
        values = await self.reservation_values(item_id, case_id)
        return await self.insert("reservations", {**values, **changes})

    async def end_reservation(self, reservation_id: uuid.UUID, status: str) -> None:
        await self.web.execute(
            """
            UPDATE reservations
               SET status = $2, ended_at = now(), ended_by_id = $3,
                   cancel_reason = CASE WHEN $2 = 'cancelled' THEN 'No match' END
             WHERE id = $1
            """,
            reservation_id,
            status,
            await self.user(),
        )

    async def event(self, event_type: str, **changes: object) -> uuid.UUID:
        values: dict[str, object] = {
            "event_type": event_type,
            "actor_id": changes.pop("actor_id", None) or await self.user(),
            "client_action_id": uuid.uuid4(),
        }
        return await self.insert("case_events", {**values, **changes})

    async def message(
        self, case_id: uuid.UUID, connection: Connection | None = None, /, **changes: object
    ) -> uuid.UUID:
        """A complete message from a passenger, unless changed."""
        values: dict[str, object] = {
            "case_id": case_id,
            "seq": next(self._numbers),
            "sender_type": "passenger",
            "content": "My earbuds are gone",
            "status": "complete",
        }
        if changes.get("sender_type", "passenger") in ("passenger", "operator"):
            values["sender_id"] = changes.pop("sender_id", None) or await self.user("passenger")
            values["client_message_id"] = uuid.uuid4()
        return await self.insert("messages", {**values, **changes}, connection)

    async def reply(
        self, case_id: uuid.UUID, question_id: uuid.UUID | None = None, **changes: object
    ) -> uuid.UUID:
        """An assistant reply that has just started streaming."""
        values: dict[str, object] = {
            "sender_type": "assistant",
            "content": "",
            "status": "streaming",
            "reply_to_id": question_id or await self.message(case_id),
        }
        return await self.message(case_id, **{**values, **changes})

    async def summary(self, case_id: uuid.UUID, **changes: object) -> uuid.UUID:
        values: dict[str, object] = {"case_id": case_id}
        values["last_message_id"] = changes.pop("last_message_id", None) or await self.message(
            case_id
        )
        return await self.insert("summaries", {**values, **changes})

    async def run(
        self,
        message_id: uuid.UUID | None = None,
        summary_id: uuid.UUID | None = None,
        lease: timedelta = timedelta(seconds=15),
    ) -> uuid.UUID:
        """A running AI call, for a new reply unless one is given. Uses the database clock."""
        if message_id is None and summary_id is None:
            message_id = await self.reply(await self.case())
        now = await self.web.fetchval("SELECT clock_timestamp()")
        values: dict[str, object] = {
            "message_id": message_id,
            "summary_id": summary_id,
            "worker_id": uuid.uuid4(),
            "lease_expires_at": now + lease,
        }
        return await self.insert("model_runs", values)

    async def value(self, table: str, column: str, row_id: uuid.UUID) -> object:
        return await self.web.fetchval(f"SELECT {column} FROM {table} WHERE id = $1", row_id)

    async def set(self, table: str, row_id: uuid.UUID, **changes: object) -> str:
        """Update one row as the web role, and return PostgreSQL's answer, such as UPDATE 1."""
        columns = ", ".join(f"{name} = ${number}" for number, name in enumerate(changes, start=2))
        return await self.web.execute(
            f"UPDATE {table} SET {columns} WHERE id = $1", row_id, *changes.values()
        )


Action = Callable[["Connection"], Awaitable[object]]


async def race(
    first: Connection, second: Connection, first_does: Action, second_does: Action
) -> None:
    """Make two transactions overlap for certain.

    The first one acts and stays open. The second one starts, and must be waiting for the first
    before the first commits. Any error comes from the second one.
    """
    transaction = first.transaction()
    await transaction.start()
    await first_does(first)

    async def run_second() -> None:
        async with second.transaction():
            await second_does(second)

    waiting = asyncio.create_task(run_second())
    try:
        await until_blocked(first, second, waiting)
    finally:
        await transaction.commit()
    await waiting


async def until_blocked(
    observer: Connection, blocked: Connection, task: asyncio.Task[None]
) -> None:
    """Return as soon as PostgreSQL reports that the second connection waits for a lock."""
    for _ in range(500):
        if await observer.fetchval(
            "SELECT cardinality(pg_blocking_pids($1)) > 0", blocked.get_server_pid()
        ):
            return
        if task.done():
            break
        await asyncio.sleep(0.01)
    pytest.fail("The two transactions never overlapped, so this test proves nothing.")
