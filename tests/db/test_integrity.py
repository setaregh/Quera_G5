"""The integrity check finds each problem it promises to find, and nothing in healthy data."""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta

import asyncpg
import pytest
from sqlalchemy import URL

from app.core.config import Environment
from migrations.seed import seed
from scripts.check_integrity import CHECKS, CheckFailedError, Finding, find_problems, report
from tests.db.records import Records

CLOSED_AT = datetime(2026, 1, 6, tzinfo=UTC)
Broken = Callable[[Records], Awaitable[uuid.UUID]]


async def untold_reservation(records: Records) -> uuid.UUID:
    case = await records.case()
    reservation = await records.reservation(await records.item(), case)
    return await records.event("reserved", case_id=case, reservation_id=reservation, reason="Match")


async def closed_case_with_item(records: Records) -> uuid.UUID:
    case = await records.case()
    await records.reservation(await records.item(), case)
    await close(records, case, "not_delivered")
    return case


async def delivered_without_item(records: Records) -> uuid.UUID:
    case = await records.case()
    await close(records, case, "delivered")
    return case


async def forgotten_run(records: Records) -> uuid.UUID:
    return await records.run(lease=timedelta(minutes=-2))


async def reply_of_failed_run(records: Records) -> uuid.UUID:
    reply = await records.reply(await records.case())
    run = await records.run(reply)
    ended = {"status": "failed", "end_reason": "provider_error", "lease_expires_at": None}
    await records.set("model_runs", run, **ended)
    await records.set("messages", reply, status="complete")
    return reply


async def reply_without_run(records: Records) -> uuid.UUID:
    reply = await records.reply(await records.case())
    await records.set("messages", reply, status="complete")
    return reply


async def case_of_passenger(records: Records) -> uuid.UUID:
    return await records.case(assigned_operator_id=await records.user("passenger"))


async def trip_of_operator(records: Records) -> uuid.UUID:
    return await records.trip(passenger_id=await records.user("operator"))


async def close(records: Records, case: uuid.UUID, outcome: str) -> None:
    reason = "Not found" if outcome == "not_delivered" else None
    changes = {"close_outcome": outcome, "close_reason": reason, "closed_at": CLOSED_AT}
    await records.set("cases", case, status="closed", **changes)


BROKEN: dict[Broken, str] = {
    untold_reservation: "Event that the passenger was never told about",
    closed_case_with_item: "Closed case that still holds an item",
    delivered_without_item: "Case closed as delivered, although nothing was delivered",
    forgotten_run: "AI run without a worker that nothing has ended",
    reply_of_failed_run: "Complete reply whose AI run did not succeed",
    reply_without_run: "Complete reply whose AI run did not succeed",
    case_of_passenger: "Case assigned to someone who is not an operator",
    trip_of_operator: "Trip of someone who is not a passenger",
}


@pytest.mark.parametrize("break_it", BROKEN, ids=lambda broken: broken.__name__)
async def test_problem_is_found(
    records: Records, database_url: Callable[[str], URL], break_it: Broken
) -> None:
    row_id = await break_it(records)

    findings = await find_problems(database_url("app_readonly"))

    assert findings == [Finding(BROKEN[break_it], [str(row_id)])]


def test_every_check_has_a_test() -> None:
    assert {check.problem for check in CHECKS} == set(BROKEN.values())


async def test_healthy_data_has_no_findings(
    records: Records, database_url: Callable[[str], URL]
) -> None:
    """Includes one click that caused two events but only one message."""
    await seed(database_url("app_migrator"), Environment.TEST)
    case, actor, click = await records.case(), await records.user(), uuid.uuid4()
    reservation = await records.reservation(await records.item(), case)
    await records.end_reservation(reservation, "delivered")
    await close(records, case, "delivered")
    same_click = {"case_id": case, "actor_id": actor, "client_action_id": click}
    delivered = await records.event("delivered", **same_click, reservation_id=reservation)
    await records.event("closed", **same_click)
    await records.message(case, sender_type="system", event_id=delivered)
    await records.run()  # a reply that is being written right now

    assert await find_problems(database_url("app_readonly")) == []


async def test_check_that_cannot_run_is_not_a_success(database_url: Callable[[str], URL]) -> None:
    url = database_url("app_readonly")

    with pytest.raises(CheckFailedError, match="Cannot connect"):
        await find_problems(url.set(database="no_such_database"))
    with pytest.raises(CheckFailedError, match="no tables"):
        await find_problems(url.set(database="postgres"))


async def test_check_cannot_change_anything(connect: Callable[[str], Awaitable[object]]) -> None:
    connection = await connect("app_readonly")
    assert isinstance(connection, asyncpg.Connection)

    with pytest.raises(asyncpg.ReadOnlySQLTransactionError):
        await connection.execute("UPDATE cases SET item_type = 'phone'")


def test_report_names_the_problem_and_shortens_long_lists() -> None:
    text = report("lost_items", [Finding("Closed case that still holds an item", list("abcdefg"))])

    assert "Closed case that still holds an item: 7" in text
    assert "and 2 more" in text
    assert "No problems found" in report("lost_items", [])
