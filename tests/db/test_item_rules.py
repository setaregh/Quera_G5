"""One physical item is held for one passenger at a time, even after duplicates are merged."""

from __future__ import annotations

import asyncio
import uuid
from typing import TYPE_CHECKING

import asyncpg
import pytest

from tests.db.records import FOUND_AT, Records, race, refused_by

if TYPE_CHECKING:
    from tests.db.connections import Connect, Connection

ONE_LIVE = "uq_reservations_one_live_per_item"
NOT_MERGED = "fk_reservations_live_item_unmerged"
MARK_MERGED = """
    UPDATE found_items SET merged_into_id = $2, merged_at = now(), merged_by_id = $3 WHERE id = $1
"""


# Reservations


@pytest.mark.parametrize("status", ["active", "delivered"])
async def test_item_with_a_live_reservation_cannot_be_reserved(
    records: Records, status: str
) -> None:
    item = await records.item()
    reservation = await records.reservation(item)
    if status == "delivered":
        await records.end_reservation(reservation, status)

    with refused_by(ONE_LIVE):
        await records.reservation(item)


async def test_cancelled_reservation_frees_the_item(records: Records) -> None:
    item = await records.item()
    await records.end_reservation(await records.reservation(item), "cancelled")

    await records.reservation(item)


async def test_two_reservations_at_once_leave_one(records: Records, connect: Connect) -> None:
    item = await records.item()
    first, second = await records.reservation_values(item), await records.reservation_values(item)

    with refused_by(ONE_LIVE):
        await race(
            records.web,
            await connect("app_user"),
            lambda connection: records.insert("reservations", first, connection),
            lambda connection: records.insert("reservations", second, connection),
        )

    assert await records.web.fetchval("SELECT count(*) FROM reservations") == 1


@pytest.mark.parametrize("ended_as", ["cancelled", "delivered"])
@pytest.mark.parametrize("new_status", ["active", "cancelled", "delivered"])
async def test_ended_reservation_is_final(records: Records, ended_as: str, new_status: str) -> None:
    reservation = await records.reservation(await records.item())
    await records.end_reservation(reservation, ended_as)

    with refused_by("tr_reservations_ended_is_final"):
        await records.set("reservations", reservation, status=new_status)


async def test_repeated_cancel_does_not_touch_the_next_reservation(records: Records) -> None:
    """The browser repeats an old cancel after another passenger has reserved the item."""
    item = await records.item()
    old = await records.reservation(item)
    await records.end_reservation(old, "cancelled")
    new = await records.reservation(item)

    with refused_by("tr_reservations_ended_is_final"):
        await records.end_reservation(old, "cancelled")

    assert await records.value("reservations", "status", new) == "active"


@pytest.mark.parametrize(
    ("rule", "changes"),
    [
        ("ck_reservations_ended", {"status": "delivered"}),
        ("ck_reservations_cancel_reason", {"cancel_reason": "No match"}),
    ],
)
async def test_reservation_must_be_complete(
    records: Records, rule: str, changes: dict[str, object]
) -> None:
    item = await records.item()

    with refused_by(rule):
        await records.reservation(item, **changes)


async def test_reservation_status_is_from_the_list(records: Records) -> None:
    item, operator = await records.item(), await records.user()

    with refused_by("ck_reservations_status"):
        await records.reservation(item, status="lost", ended_at=FOUND_AT, ended_by_id=operator)


async def test_reservation_needs_a_reason(records: Records) -> None:
    item = await records.item()

    with pytest.raises(asyncpg.NotNullViolationError, match="reserve_reason"):
        await records.reservation(item, reserve_reason=None)


# Merging


async def test_merged_codes_lead_to_one_item(records: Records) -> None:
    """F-71 and F-82 describe one item. F-93 comes from another car and stays separate."""
    first, second, other = [await records.item() for _ in range(3)]
    for item in (first, second, other):
        await records.report(item)

    await records.merge(second, first)

    reports = await records.web.fetch("SELECT item_id, original_item_id FROM driver_reports")
    assert {tuple(row) for row in reports} == {(first, first), (first, second), (other, other)}


async def test_stale_page_cannot_reserve_a_merged_item(records: Records) -> None:
    kept, duplicate = await records.item(), await records.item()
    reservation = await records.reservation(kept)
    await records.merge(duplicate, kept)

    with refused_by(NOT_MERGED):
        await records.reservation(duplicate)

    assert await records.value("reservations", "status", reservation) == "active"


@pytest.mark.parametrize("status", ["active", "delivered"])
async def test_item_with_a_live_reservation_cannot_be_merged_away(
    records: Records, status: str
) -> None:
    item, other = await records.item(), await records.item()
    reservation = await records.reservation(item)
    if status == "delivered":
        await records.end_reservation(reservation, status)

    with refused_by(NOT_MERGED):
        await records.merge(item, other)


async def test_two_reserved_items_can_be_merged_after_one_is_cancelled(records: Records) -> None:
    kept, duplicate = await records.item(), await records.item()
    await records.reservation(kept)
    blocking = await records.reservation(duplicate)
    with refused_by(NOT_MERGED):
        await records.merge(duplicate, kept)

    await records.end_reservation(blocking, "cancelled")
    await records.merge(duplicate, kept)

    assert await records.value("reservations", "item_id", blocking) == duplicate


async def test_free_duplicate_can_be_merged_into_a_delivered_item(records: Records) -> None:
    delivered, duplicate = await records.item(), await records.item()
    await records.end_reservation(await records.reservation(delivered), "delivered")

    await records.merge(duplicate, delivered)

    with refused_by(NOT_MERGED):
        await records.reservation(duplicate)


async def test_item_cannot_be_merged_into_itself(records: Records) -> None:
    item = await records.item()

    with refused_by("ck_found_items_not_self"):
        await records.merge(item, item)


async def test_item_cannot_be_merged_into_a_merged_item(records: Records) -> None:
    kept, merged, third = [await records.item() for _ in range(3)]
    await records.merge(merged, kept)

    with refused_by("fk_found_items_target_unmerged"):
        await records.merge(third, merged)


async def test_item_that_others_were_merged_into_needs_them_moved_first(records: Records) -> None:
    first, second, third = [await records.item() for _ in range(3)]
    await records.merge(second, first)
    with refused_by("fk_found_items_target_unmerged"):
        await records.web.execute(MARK_MERGED, first, third, await records.user())

    await records.merge(first, third)

    assert await records.value("found_items", "merged_into_id", second) == third


async def test_one_statement_cannot_merge_two_items_into_each_other(records: Records) -> None:
    first, second = await records.item(), await records.item()

    with refused_by("fk_found_items_target_unmerged"):
        await records.web.execute(
            """
            UPDATE found_items
               SET merged_into_id = CASE id WHEN $1 THEN $2::uuid ELSE $1::uuid END,
                   merged_at = now(), merged_by_id = $3
             WHERE id IN ($1, $2)
            """,
            first,
            second,
            await records.user(),
        )


async def test_merge_records_who_and_when(records: Records) -> None:
    item, target = await records.item(), await records.item()

    with refused_by("ck_found_items_merge_complete"):
        await records.set("found_items", item, merged_into_id=target)


async def test_report_never_points_at_a_merged_item(records: Records) -> None:
    kept, duplicate = await records.item(), await records.item()
    await records.report(duplicate)
    with refused_by("fk_driver_reports_item_unmerged"):
        await records.web.execute(MARK_MERGED, duplicate, kept, await records.user())

    await records.merge(duplicate, kept)

    with refused_by("fk_driver_reports_item_unmerged"):
        await records.report(duplicate)


async def test_repeated_report_is_saved_once(records: Records) -> None:
    operator, request = await records.user(), uuid.uuid4()
    item = await records.item()
    await records.report(item, created_by_id=operator, client_report_id=request)

    with refused_by("uq_driver_reports_client_id"):
        await records.report(item, created_by_id=operator, client_report_id=request)


async def test_report_codes_are_unique(records: Records) -> None:
    item = await records.item()
    await records.report(item, tracking_code="F-71")

    with refused_by("uq_driver_reports_tracking_code"):
        await records.report(item, tracking_code="F-71")


# Merging and reserving at the same time


async def test_merge_waits_for_a_reservation_and_then_fails(
    records: Records, connect: Connect
) -> None:
    kept, duplicate = await records.item(), await records.item()
    values, operator = await records.reservation_values(duplicate), await records.user()

    with refused_by(NOT_MERGED):
        await race(
            records.web,
            await connect("app_user"),
            lambda connection: records.insert("reservations", values, connection),
            lambda connection: connection.execute(MARK_MERGED, duplicate, kept, operator),
        )


async def test_reservation_waits_for_a_merge_and_then_fails(
    records: Records, connect: Connect
) -> None:
    kept, duplicate = await records.item(), await records.item()
    values, operator = await records.reservation_values(duplicate), await records.user()

    with refused_by(NOT_MERGED):
        await race(
            records.web,
            await connect("app_user"),
            lambda connection: connection.execute(MARK_MERGED, duplicate, kept, operator),
            lambda connection: records.insert("reservations", values, connection),
        )


async def test_opposite_merges_never_form_a_cycle(records: Records, connect: Connect) -> None:
    """Even if code skips the agreed lock order. PostgreSQL stops one of the two each time."""
    second_connection = await connect("app_user")
    operator = await records.user()

    async def merge(connection: Connection, source: uuid.UUID, target: uuid.UUID) -> None:
        async with connection.transaction():
            await connection.execute(MARK_MERGED, source, target, operator)

    for _ in range(3):  # each deadlock takes PostgreSQL a second to notice
        first, second = await records.item(), await records.item()
        results = await asyncio.gather(
            merge(records.web, first, second),
            merge(second_connection, second, first),
            return_exceptions=True,
        )
        for result in results:
            assert result is None or isinstance(
                result, asyncpg.ForeignKeyViolationError | asyncpg.DeadlockDetectedError
            )
        merged = await records.web.fetchval(
            "SELECT count(*) FROM found_items WHERE id IN ($1, $2) AND is_merged", first, second
        )
        assert merged < 2
