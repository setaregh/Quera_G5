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

from app.db import leases
from app.db.engine import Database, create_database
from app.db.enums import MessageStatus, RunEndReason, RunStatus
from app.db.leases import (
    OwnershipLostError,
    RunOwner,
    end_expired_runs,
    end_run,
    new_lease,
    owned_run,
    sweep_expired_runs,
)
from app.models import Message, ModelRun
from tests.db.records import Records

if TYPE_CHECKING:
    from app.core.config import WebSettings
    from tests.db.conftest import Connect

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


async def finish(database: Database, owner: RunOwner, reply: uuid.UUID, case: uuid.UUID) -> None:
    async with (
        database.background_sessions() as session,
        owned_run(session, owner, case_id=case) as run,
    ):
        (await session.get_one(Message, reply)).status = MessageStatus.COMPLETE
        end_run(run, RunStatus.SUCCEEDED, RunEndReason.COMPLETED)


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
    assert 14 < await seconds_left(records, run) <= 15

    await write(database, owner, reply, "colour?")
    await finish(database, owner, reply, case)
    assert await records.value("messages", "content", reply) == "Which colour?"
    assert await records.value("messages", "status", reply) == "complete"
    assert await records.value("model_runs", "status", run) == "succeeded"


async def test_run_created_through_the_models_has_an_owner(
    database: Database, records: Records
) -> None:
    reply = await records.reply(await records.case())
    worker_id = uuid.uuid4()

    async with database.background_sessions() as session, session.begin():
        run = ModelRun(message_id=reply, worker_id=worker_id, lease_expires_at=new_lease())
        session.add(run)
        await session.flush()
        owner = RunOwner.of(run)

    assert owner.worker_id == worker_id
    await write(database, owner, reply, "Hello")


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
    run = await records.run(reply, lease=timedelta(milliseconds=300))
    owner = await owner_of(records, run)

    async def write_slowly() -> None:
        async with database.background_sessions() as session, owned_run(session, owner):
            (await session.get_one(Message, reply)).content = "Too late"
            await session.flush()
            await asyncio.sleep(0.5)

    with pytest.raises(OwnershipLostError):
        await write_slowly()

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
        await until_someone_waits(records)
        cancelled = {"status": "cancelled", "end_reason": "passenger_stopped"}
        await records.set("model_runs", run, **cancelled, lease_expires_at=None)
        await records.set("messages", reply, status="interrupted")

    assert await sweep == 0
    assert await records.value("model_runs", "end_reason", run) == "passenger_stopped"


async def until_someone_waits(records: Records) -> None:
    """Asks on the other connection. Inside a transaction, PostgreSQL repeats its first answer."""
    for _ in range(500):
        if await records.owner.fetchval(
            "SELECT count(*) FROM pg_stat_activity WHERE $1 = ANY(pg_blocking_pids(pid))",
            records.web.get_server_pid(),
        ):
            return
        await asyncio.sleep(0.01)
    pytest.fail("The sweep never waited, so this test proves nothing.")


async def test_two_sweeps_end_each_run_once(database: Database, records: Records) -> None:
    for _ in range(10):
        await records.run(lease=EXPIRED)

    ended = await asyncio.gather(
        end_expired_runs(database.background_sessions),
        end_expired_runs(database.background_sessions),
    )

    assert sum(ended) == 10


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
            await finish(database, old_worker, old_reply, case)

        await write(other_process, new_worker, new_reply, "colour?")
        await finish(other_process, new_worker, new_reply, case)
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
            await finish(database, owner, reply, case)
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
    try:
        await asyncio.sleep(0.15)
        await owner.execute("ALTER TABLE hidden RENAME TO model_runs")
        run = await records.run(lease=EXPIRED)
        await asyncio.sleep(0.3)
    finally:
        await owner.execute("ALTER TABLE IF EXISTS hidden RENAME TO model_runs")
        sweep.cancel()

    assert "will try again" in caplog.text
    assert await records.value("model_runs", "status", run) == "abandoned"
