"""Only the worker that holds a valid lease can write the result of an AI call.

These tests cover what the database refuses. The worker and sweep code that uses these rules is
tested with that code.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import pytest

from tests.db.records import Records, refused_by

EXPIRED = timedelta(seconds=-1)
LATER = datetime(2100, 1, 1, tzinfo=UTC)
FINISHED = {"status": "succeeded", "end_reason": "completed", "lease_expires_at": None}
ABANDONED = {"status": "abandoned", "end_reason": "lease_expired", "lease_expires_at": None}


async def test_live_lease_can_be_renewed_and_the_run_finished(records: Records) -> None:
    run = await records.run()

    await records.set("model_runs", run, lease_expires_at=LATER)
    await records.set("model_runs", run, **FINISHED)

    assert await records.value("model_runs", "status", run) == "succeeded"


@pytest.mark.parametrize(
    "change",
    [
        {"lease_expires_at": LATER},
        FINISHED,
        {"status": "failed", "end_reason": "provider_error", "lease_expires_at": None},
    ],
    ids=["renew", "finish", "fail"],
)
async def test_expired_lease_is_lost(records: Records, change: dict[str, object]) -> None:
    """Even before a sweep has run, and even if the worker forgets to check."""
    run = await records.run(lease=EXPIRED)

    with refused_by("tr_model_runs_expired_lease_is_lost"):
        await records.set("model_runs", run, **change)


async def test_lease_that_expires_while_waiting_for_a_lock_is_lost(records: Records) -> None:
    """The lease is valid when the statement starts, but not when it gets the row."""
    run = await records.run(lease=timedelta(milliseconds=300))

    async def renew_after_waiting() -> None:
        await records.set("model_runs", run, lease_expires_at=LATER)

    transaction = records.owner.transaction()
    await transaction.start()
    await records.owner.execute("SELECT 1 FROM model_runs WHERE id = $1 FOR UPDATE", run)
    renewal = asyncio.create_task(renew_after_waiting())
    await asyncio.sleep(0.5)
    await transaction.rollback()

    with refused_by("tr_model_runs_expired_lease_is_lost"):
        await renewal


@pytest.mark.parametrize(
    "change",
    [
        ABANDONED,
        {"status": "cancelled", "end_reason": "operator_took_over", "lease_expires_at": None},
    ],
    ids=["swept", "cancelled"],
)
async def test_expired_run_can_be_ended_by_others(
    records: Records, change: dict[str, object]
) -> None:
    run = await records.run(lease=EXPIRED)

    await records.set("model_runs", run, **change)


async def test_live_run_cannot_be_abandoned(records: Records) -> None:
    run = await records.run()

    with refused_by("tr_model_runs_live_lease_is_kept"):
        await records.set("model_runs", run, **ABANDONED)


async def test_ended_run_is_final(records: Records) -> None:
    run = await records.run()
    await records.set("model_runs", run, **FINISHED)

    with refused_by("tr_model_runs_ended_is_final"):
        await records.set("model_runs", run, total_ms=4000)


async def test_later_run_has_a_higher_token(records: Records) -> None:
    first, second = await records.run(), await records.run()

    in_order = await records.web.fetch("SELECT id FROM model_runs ORDER BY fencing_token")
    assert [row["id"] for row in in_order] == [first, second]


async def test_reply_or_summary_has_one_run(records: Records) -> None:
    case = await records.case()
    reply, summary = await records.reply(case), await records.summary(case)
    await records.run(reply)
    await records.run(summary_id=summary)

    with refused_by("uq_model_runs_message"):
        await records.run(reply)
    with refused_by("uq_model_runs_summary"):
        await records.run(summary_id=summary)
    with refused_by("ck_model_runs_one_parent"):
        await records.run(await records.reply(case), summary_id=await records.summary(case))


@pytest.mark.parametrize(
    ("rule", "values"),
    [
        ("ck_model_runs_status", {"status": "lost"}),
        ("ck_model_runs_lease", {"status": "succeeded", "end_reason": "completed"}),
        ("ck_model_runs_counts", {"input_tokens": -1}),
        ("ck_model_runs_end_reason", {"end_reason": "completed"}),
        ("ck_model_runs_end_reason", {"status": "failed", "end_reason": "passenger_stopped"}),
        ("ck_model_runs_end_reason", {"status": "cancelled", "end_reason": "provider_error"}),
        ("ck_model_runs_end_reason", {"status": "abandoned", "end_reason": None}),
        ("uq_model_runs_fencing_token", {"fencing_token": 1}),
    ],
)
async def test_run_must_be_consistent(
    records: Records, rule: str, values: dict[str, object]
) -> None:
    """Checked as the table owner. The web role may not even name status or fencing_token."""
    reply = await records.reply(await records.case())
    run = {"message_id": reply, "worker_id": uuid.uuid4(), "lease_expires_at": LATER}
    if rule == "uq_model_runs_fencing_token":
        other = await records.reply(await records.case())
        await records.insert("model_runs", {**run, **values, "message_id": other}, records.owner)
    if "status" in values and rule != "ck_model_runs_lease":  # an ended run has no lease
        run["lease_expires_at"] = None

    with refused_by(rule):
        await records.insert("model_runs", {**run, **values}, records.owner)
