"""A worker that lost its AI run writes nothing, however late it notices.

The worker here stands in for the real one, which belongs to the chat module. The ownership checks,
the sweep and the database are the real ones.
"""

from __future__ import annotations

import asyncio
import random
import uuid
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest
from sqlalchemy import func

from app.db import leases
from app.db.engine import Database, create_database
from app.db.enums import RunEndReason
from app.db.leases import (
    OwnershipLostError,
    RunOwner,
    end_expired_runs,
    end_run,
    owned_run,
    start_run,
    sweep_expired_runs,
)
from app.db.locks import lock_case, lock_model_run
from app.models import Message, Summary
from tests.db.connections import eventually, until_blocks
from tests.db.records import Records

if TYPE_CHECKING:
    from app.core.config import WebSettings
    from tests.db.connections import Connect

EXPIRED = timedelta(seconds=-1)


async def owner_of(records: Records, run: uuid.UUID) -> RunOwner:
    row = await records.web.fetchrow(
        "SELECT worker_id, fencing_token FROM model_runs WHERE id = $1", run
    )
    assert row is not None
    return RunOwner(run, row["worker_id"], row["fencing_token"])


async def write(database: Database, owner: RunOwner, reply: uuid.UUID, piece: str) -> None:
    """Save the next piece of a reply, the way the chat worker will."""
    async with database.background_sessions() as session, owned_run(session, owner):
        (await session.get_one(Message, reply)).content += piece


async def finish(database: Database, owner: RunOwner, case: uuid.UUID) -> None:
    async with (
        database.background_sessions() as session,
        owned_run(session, owner, case_id=case) as run,
    ):
        await end_run(session, run, RunEndReason.COMPLETED)


async def seconds_left(records: Records, run: uuid.UUID) -> float:
    return float(
        await records.web.fetchval(
            "SELECT extract(epoch FROM lease_expires_at - clock_timestamp()) "
            "FROM model_runs WHERE id = $1",
            run,
        )
    )


async def test_each_write_renews_the_lease_and_the_last_one_ends_it(
    database: Database, records: Records
) -> None:
    case = await records.case()
    reply = await records.reply(case)
    run = await records.run(reply, lease=timedelta(seconds=2))
    owner = await owner_of(records, run)

    await write(database, owner, reply, "Which ")
    assert await seconds_left(records, run) > 5

    await write(database, owner, reply, "colour?")
    await finish(database, owner, case)
    assert await records.value("messages", "content", reply) == "Which colour?"
    assert await records.value("messages", "status", reply) == "complete"
    assert await records.value("model_runs", "status", run) == "succeeded"


async def test_started_run_belongs_to_its_worker(database: Database, records: Records) -> None:
    case = await records.case()
    reply, summary = await records.reply(case), await records.summary(case)

    async with database.background_sessions() as session, session.begin():
        owner = await start_run(session, message_id=reply)
        of_summary = await start_run(session, summary_id=summary)

    await write(database, owner, reply, "Hello")
    assert await records.value("messages", "content", reply) == "Hello"
    assert await records.value("model_runs", "summary_id", of_summary.run_id) == summary
    assert of_summary.fencing_token > owner.fencing_token


@pytest.mark.parametrize("wrong", ["worker_id", "fencing_token"])
async def test_only_the_owner_may_write(database: Database, records: Records, wrong: str) -> None:
    reply = await records.reply(await records.case())
    owner = await owner_of(records, await records.run(reply))
    pretender = RunOwner(
        owner.run_id,
        uuid.uuid4() if wrong == "worker_id" else owner.worker_id,
        owner.fencing_token + 1 if wrong == "fencing_token" else owner.fencing_token,
    )

    with pytest.raises(OwnershipLostError):
        await write(database, pretender, reply, "Hello")

    assert await records.value("messages", "content", reply) == ""


async def test_expired_lease_is_lost_before_any_sweep(database: Database, records: Records) -> None:
    reply = await records.reply(await records.case())
    owner = await owner_of(records, await records.run(reply, lease=EXPIRED))
    steps: list[str] = []

    async def write_too_late() -> None:
        async with database.background_sessions() as session, owned_run(session, owner):
            steps.append("started")

    with pytest.raises(OwnershipLostError):
        await write_too_late()

    assert steps == []


async def test_lease_that_ends_during_the_write_is_lost(
    database: Database, records: Records
) -> None:
    """The check passes, and only the database notices. The worker sees the same error."""
    reply = await records.reply(await records.case())
    owner = await owner_of(records, await records.run(reply))

    async def write_while_the_lease_ends() -> None:
        async with database.background_sessions() as session, owned_run(session, owner) as run:
            (await session.get_one(Message, reply)).content = "Too late"
            run.lease_expires_at = func.clock_timestamp()
            await session.flush()

    with pytest.raises(OwnershipLostError):
        await write_while_the_lease_ends()

    assert await records.value("messages", "content", reply) == ""


async def test_sweep_ends_only_what_has_expired(database: Database, records: Records) -> None:
    case = await records.case()
    lost_reply, live_reply = await records.reply(case), await records.reply(case)
    summary = await records.summary(case)
    lost = await records.run(lost_reply, lease=EXPIRED)
    live = await records.run(live_reply)
    lost_summary = await records.run(summary_id=summary, lease=EXPIRED)

    assert await end_expired_runs(database.background_sessions) == 2
    assert await end_expired_runs(database.background_sessions) == 0

    for run in (lost, lost_summary):
        assert await records.value("model_runs", "status", run) == "abandoned"
        assert await records.value("model_runs", "end_reason", run) == "lease_expired"
    assert await records.value("messages", "status", lost_reply) == "interrupted"
    assert await records.value("summaries", "status", summary) == "failed"
    assert await records.value("model_runs", "status", live) == "running"
    assert await records.value("messages", "status", live_reply) == "streaming"


@pytest.mark.parametrize(
    ("reason", "run_status", "reply_status", "summary_status"),
    [
        (RunEndReason.PROVIDER_ERROR, "failed", "failed", "failed"),
        (RunEndReason.PROVIDER_TIMEOUT, "failed", "failed", "failed"),
        (RunEndReason.OPERATOR_TOOK_OVER, "cancelled", "interrupted", "failed"),
        (RunEndReason.PASSENGER_STOPPED, "cancelled", "interrupted", "failed"),
        (RunEndReason.REPLACED_BY_RETRY, "cancelled", "interrupted", "failed"),
    ],
)
async def test_ending_a_run_ends_what_it_was_writing(
    database: Database,
    records: Records,
    reason: RunEndReason,
    run_status: str,
    reply_status: str,
    summary_status: str,
) -> None:
    """Otherwise the reply would look active forever, and nobody could try again."""
    case = await records.case()
    question = await records.message(case)
    reply, summary = await records.reply(case, question), await records.summary(case)
    runs = [await records.run(reply), await records.run(summary_id=summary)]

    for run_id in runs:
        async with database.request_sessions() as session, session.begin():
            await lock_case(session, case)
            await end_run(session, await lock_model_run(session, run_id), reason)

    assert [await records.value("model_runs", "status", run) for run in runs] == [run_status] * 2
    assert await records.value("messages", "status", reply) == reply_status
    assert await records.value("summaries", "status", summary) == summary_status
    await records.reply(case, question)


@pytest.mark.parametrize("reason", RunEndReason)
async def test_code_and_database_know_every_reason(
    database: Database, records: Records, reason: RunEndReason
) -> None:
    """A new reason needs a status in ``leases.py`` and a migration of the check constraint."""
    reply = await records.reply(await records.case())
    lease = EXPIRED if reason is RunEndReason.LEASE_EXPIRED else timedelta(minutes=1)
    run_id = await records.run(reply, lease=lease)

    async with database.request_sessions() as session, session.begin():
        await end_run(session, await lock_model_run(session, run_id), reason)

    assert await records.value("model_runs", "end_reason", run_id) == reason
    assert await records.value("messages", "status", reply) != "streaming"


async def test_finished_summary_waits_for_review(database: Database, records: Records) -> None:
    summary = await records.summary(await records.case())
    owner = await owner_of(records, await records.run(summary_id=summary))

    async with database.background_sessions() as session, owned_run(session, owner) as run:
        row = await session.get_one(Summary, summary)
        row.item_details, row.open_points, row.next_question = "Case", "Colour", "Which colour?"
        await end_run(session, run, RunEndReason.COMPLETED)

    assert await records.value("summaries", "status", summary) == "draft"


async def test_ending_a_run_again_changes_nothing(database: Database, records: Records) -> None:
    """The reply was finished a moment before the operator accepted the case."""
    case = await records.case()
    reply = await records.reply(case)
    owner = await owner_of(records, await records.run(reply))
    await finish(database, owner, case)

    async with database.request_sessions() as session, session.begin():
        await lock_case(session, case)
        run = await lock_model_run(session, owner.run_id)
        await end_run(session, run, RunEndReason.OPERATOR_TOOK_OVER)

    assert await records.value("messages", "status", reply) == "complete"


async def test_run_that_cannot_be_ended_does_not_stop_the_others(
    database: Database, records: Records, caplog: pytest.LogCaptureFixture
) -> None:
    stuck = await records.run(await records.reply(await records.case()), lease=EXPIRED * 2)
    other = await records.run(lease=EXPIRED)
    await records.owner.execute(
        f"""
        CREATE FUNCTION fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
            RAISE EXCEPTION 'stuck'; END $$;
        CREATE TRIGGER stuck BEFORE UPDATE ON model_runs FOR EACH ROW
            WHEN (OLD.id = '{stuck}') EXECUTE FUNCTION fail()
        """
    )
    try:
        assert await end_expired_runs(database.background_sessions) == 1
    finally:
        await records.owner.execute("DROP FUNCTION fail CASCADE")

    assert await records.value("model_runs", "status", other) == "abandoned"
    assert f"Could not end AI run {stuck}" in caplog.text


async def test_run_that_ends_while_the_sweep_waits_is_left_alone(
    database: Database, records: Records
) -> None:
    """The passenger pressed stop just before the sweep reached the reply."""
    case = await records.case()
    reply = await records.reply(case)
    run = await records.run(reply, lease=EXPIRED)

    async with records.web.transaction():
        await records.web.execute("SELECT 1 FROM cases WHERE id = $1 FOR UPDATE", case)
        sweep = asyncio.create_task(end_expired_runs(database.background_sessions))
        await until_blocks(records.web, sweep)
        cancelled = {"status": "cancelled", "end_reason": "passenger_stopped"}
        await records.set("model_runs", run, **cancelled, lease_expires_at=None)
        await records.set("messages", reply, status="interrupted")

    assert await sweep == 0
    assert await records.value("model_runs", "end_reason", run) == "passenger_stopped"


async def test_worker_that_wakes_up_after_a_retry_writes_nothing(
    database: Database, web_settings: WebSettings, records: Records
) -> None:
    """The whole story: a worker hangs, another process sweeps, and the passenger tries again."""
    case = await records.case()
    question = await records.message(case)
    old_reply = await records.reply(case, question)
    old_run = await records.run(old_reply, lease=timedelta(milliseconds=200))
    old_worker = await owner_of(records, old_run)

    await asyncio.sleep(0.3)  # the old worker hangs
    other_process = create_database(web_settings)
    try:
        assert await end_expired_runs(other_process.background_sessions) == 1

        new_reply = await records.reply(case, question)
        new_worker = await owner_of(records, await records.run(new_reply))
        await write(other_process, new_worker, new_reply, "Which ")

        with pytest.raises(OwnershipLostError):
            await write(database, old_worker, old_reply, "old text")
        with pytest.raises(OwnershipLostError):
            await finish(database, old_worker, case)

        await write(other_process, new_worker, new_reply, "colour?")
        await finish(other_process, new_worker, case)
    finally:
        await other_process.close()

    assert new_worker.fencing_token > old_worker.fencing_token
    assert await records.value("messages", "content", old_reply) == ""
    assert await records.value("messages", "status", old_reply) == "interrupted"
    assert await records.value("messages", "content", new_reply) == "Which colour?"
    assert await records.value("messages", "status", new_reply) == "complete"


async def test_worker_and_sweep_never_both_win(database: Database, records: Records) -> None:
    """100 rounds in which the lease runs out at about the same moment as the last write.

    The lease becomes shorter when the worker wins and longer when it loses. Both therefore win
    often, on a fast computer as well as on a slow one.
    """
    chance = random.Random(7)  # noqa: S311  not used for security
    typical_lease = 0.01
    worker_won = 0
    for _ in range(100):
        case = await records.case()
        reply = await records.reply(case)
        lease = typical_lease * chance.uniform(0.7, 1.3)
        run = await records.run(reply, lease=timedelta(seconds=lease))
        owner = await owner_of(records, run)

        async def sweep(delay: float = chance.uniform(0, 1.3) * lease) -> None:
            await asyncio.sleep(delay)
            await end_expired_runs(database.background_sessions)

        sweeping = asyncio.create_task(sweep())
        try:
            await finish(database, owner, case)
            finished = True
        except OwnershipLostError:
            finished = False
        await sweeping
        if not finished:
            await asyncio.sleep(lease)
            await end_expired_runs(database.background_sessions)
        worker_won += finished
        typical_lease *= 0.85 if finished else 1 / 0.85

        states = (
            await records.value("model_runs", "status", run),
            await records.value("messages", "status", reply),
        )
        assert states == (("succeeded", "complete") if finished else ("abandoned", "interrupted"))

    assert 20 < worker_won < 80, "one side almost always won, so the rounds did not overlap"


async def test_sweep_continues_after_an_error(
    database: Database,
    records: Records,
    connect: Connect,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(leases, "SWEEP_EVERY_SECONDS", 0.05)
    owner = await connect("app_migrator")
    await owner.execute("ALTER TABLE model_runs RENAME TO hidden")
    sweep = asyncio.create_task(sweep_expired_runs(database.background_sessions))

    async def failure_was_logged() -> bool:
        return "will try again" in caplog.text

    try:
        await eventually(failure_was_logged)
        await owner.execute("ALTER TABLE hidden RENAME TO model_runs")
        run = await records.run(lease=EXPIRED)

        async def run_was_ended() -> bool:
            return await records.value("model_runs", "status", run) == "abandoned"

        await eventually(run_was_ended)
    finally:
        await owner.execute("ALTER TABLE IF EXISTS hidden RENAME TO model_runs")
        sweep.cancel()
