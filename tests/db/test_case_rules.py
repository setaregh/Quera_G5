"""One operator is responsible for a case, and its history is complete and permanent."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest

from tests.db.records import Records, race, refused_by, until_blocked

if TYPE_CHECKING:
    from tests.db.conftest import Connect, Connection

NOW = datetime(2026, 1, 5, 21, 0, tzinfo=UTC)
ACCEPT = """
    UPDATE cases SET status = 'in_progress', assigned_operator_id = $2, version = version + 1
     WHERE id = $1 AND status = 'waiting'
"""


# Cases


async def test_two_operators_accepting_at_once_leave_one(
    records: Records, connect: Connect
) -> None:
    case = await records.case(status="waiting")
    first, second = await records.user(), await records.user()
    answers: list[str] = []

    async def accept(connection: Connection, operator: uuid.UUID) -> None:
        answers.append(await connection.execute(ACCEPT, case, operator))

    await race(
        records.web,
        await connect("app_user"),
        lambda connection: accept(connection, first),
        lambda connection: accept(connection, second),
    )

    assert answers == ["UPDATE 1", "UPDATE 0"]
    assert await records.value("cases", "assigned_operator_id", case) == first


@pytest.mark.parametrize(
    ("rule", "changes"),
    [
        ("ck_cases_status", {"status": "lost"}),
        ("ck_cases_operator", {"status": "in_progress", "assigned_operator_id": None}),
        ("ck_cases_closed", {"status": "closed"}),
        ("ck_cases_closed", {"closed_at": NOW}),
        ("ck_cases_outcome", {"status": "closed", "closed_at": NOW, "close_outcome": "lost"}),
        (
            "ck_cases_close_reason",
            {"status": "closed", "closed_at": NOW, "close_outcome": "not_delivered"},
        ),
    ],
)
async def test_case_must_be_consistent(
    records: Records, rule: str, changes: dict[str, object]
) -> None:
    with refused_by(rule):
        await records.case(**changes)


@pytest.mark.parametrize("status", ["assistant", "waiting"])
async def test_operator_belongs_only_to_an_accepted_case(records: Records, status: str) -> None:
    operator = await records.user()

    with refused_by("ck_cases_operator"):
        await records.case(status=status, assigned_operator_id=operator)


async def test_case_codes_are_unique(records: Records) -> None:
    await records.case(tracking_code="C-14")

    with refused_by("uq_cases_tracking_code"):
        await records.case(tracking_code="C-14")


async def test_trip_ends_after_it_starts(records: Records) -> None:
    with refused_by("ck_trips_time_order"):
        await records.trip(started_at=NOW, ended_at=NOW)


async def test_people_and_cars_are_unique(records: Records) -> None:
    await records.user(username="sara")
    await records.vehicle(plate="12A345")

    with refused_by("uq_users_username"):
        await records.user(username="sara")
    with refused_by("uq_vehicles_plate"):
        await records.vehicle(plate="12A345")
    with refused_by("ck_users_role"):
        await records.user(role="supervisor")


# History


async def test_case_can_be_handed_over_again_and_again(records: Records) -> None:
    case, sara, amir = await records.case(), await records.user(), await records.user()

    for giver, receiver in ((sara, amir), (amir, sara), (sara, amir)):
        await records.event("handed_off", case_id=case, actor_id=giver, to_operator_id=receiver)

    assert await records.web.fetchval("SELECT count(*) FROM case_events") == 3


async def test_repeated_click_adds_one_event(records: Records) -> None:
    case, sara, amir = await records.case(), await records.user(), await records.user()
    click = {"actor_id": sara, "client_action_id": uuid.uuid4(), "case_id": case}
    await records.event("handed_off", **click, to_operator_id=amir)

    with refused_by("uq_case_events_action"):
        await records.event("handed_off", **click, to_operator_id=amir)

    await records.event("closed", **click)  # one click may cause two different events


@pytest.mark.parametrize("event_type", ["reserved", "reservation_cancelled", "delivered"])
async def test_reservation_event_happens_once(records: Records, event_type: str) -> None:
    case = await records.case()
    reservation = await records.reservation(await records.item(), case)
    values = {"case_id": case, "reservation_id": reservation, "reason": "The mark matches"}
    await records.event(event_type, **values)

    with refused_by("uq_case_events_once_per_reservation"):
        await records.event(event_type, **values)


async def test_event_and_reservation_belong_to_one_case(records: Records) -> None:
    reservation = await records.reservation(await records.item())
    other_case = await records.case()

    with refused_by("fk_case_events_reservation_same_case"):
        await records.event("delivered", case_id=other_case, reservation_id=reservation)


@pytest.mark.parametrize(
    ("rule", "event_type"),
    [
        ("ck_case_events_type", "lost"),
        ("ck_case_events_handoff", "handed_off"),
        ("ck_case_events_reservation", "delivered"),
    ],
)
async def test_event_must_be_complete(records: Records, rule: str, event_type: str) -> None:
    case = await records.case()

    with refused_by(rule):
        await records.event(event_type, case_id=case)


async def test_reserving_needs_a_reason_in_the_history(records: Records) -> None:
    case = await records.case()
    reservation = await records.reservation(await records.item(), case)

    with refused_by("ck_case_events_reason"):
        await records.event("reserved", case_id=case, reservation_id=reservation)


async def test_merge_event_belongs_to_two_items_and_no_case(records: Records) -> None:
    source, target, case = await records.item(), await records.item(), await records.case()
    await records.event("items_merged", item_id=source, target_item_id=target)

    with refused_by("ck_case_events_items"):
        await records.event("items_merged", item_id=source)
    with refused_by("ck_case_events_case"):
        await records.event("items_merged", item_id=source, target_item_id=target, case_id=case)
    with refused_by("ck_case_events_case"):
        await records.event("accepted")


async def test_event_is_announced_once_in_its_own_chat(records: Records) -> None:
    case, other_case = await records.case(), await records.case()
    event = await records.event("accepted", case_id=case)

    with refused_by("fk_messages_event_same_case"):
        await records.message(other_case, sender_type="system", event_id=event)
    with refused_by("ck_messages_event"):
        await records.message(case, event_id=event)

    await records.message(case, sender_type="system", event_id=event)

    with refused_by("uq_messages_event"):
        await records.message(case, sender_type="system", event_id=event)


async def test_history_keeps_the_real_order(records: Records, connect: Connect) -> None:
    """A transaction that starts early but waits for the case must not appear first."""
    case, operator = await records.case(), await records.user()
    early, late = await connect("app_user"), records.web

    async def lock_and_add(connection: Connection, event_type: str) -> None:
        await connection.execute("SELECT 1 FROM cases WHERE id = $1 FOR UPDATE", case)
        await connection.execute(
            "INSERT INTO case_events (event_type, actor_id, client_action_id, case_id) "
            "VALUES ($1, $2, $3, $4)",
            event_type,
            operator,
            uuid.uuid4(),
            case,
        )

    early_transaction, late_transaction = early.transaction(), late.transaction()
    await early_transaction.start()
    started = await early.fetchval("SELECT now()")
    await late_transaction.start()
    await lock_and_add(late, "accepted")
    waiting = asyncio.create_task(lock_and_add(early, "closed"))
    await until_blocked(late, early, waiting)
    await late_transaction.commit()
    await waiting
    await early_transaction.commit()

    history = await late.fetch("SELECT event_type, created_at FROM case_events ORDER BY created_at")
    assert [row["event_type"] for row in history] == ["accepted", "closed"]
    assert started < history[0]["created_at"]
