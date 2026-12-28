"""Only one worker may write the result of an AI call, for as long as its lease lasts.

A worker that hangs or loses its connection cannot know that others have given up on it. Every
write therefore goes through ``owned_run``, which checks the lease first and renews it::

    owner = await start_run(session, message_id=reply.id)
    ...
    async with owned_run(session, owner):
        (await session.get_one(Message, reply_id)).content += next_piece

Load the reply inside the block every time. A copy from an earlier session is not saved.

``OwnershipLostError`` means that the reply now belongs to nobody or to a newer run. The worker
must cancel its AI call and write nothing more.
"""

import asyncio
import logging
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import ColumnElement, DateTime, func, select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.enums import MessageStatus, RunEndReason, RunStatus, SummaryStatus
from app.db.locks import lock_case, lock_model_run
from app.db.rules import RUN_LOST_RULES, broken_rule
from app.models import Message, ModelRun, Summary

logger = logging.getLogger(__name__)

_RUN_STATUS = {
    RunEndReason.COMPLETED: RunStatus.SUCCEEDED,
    RunEndReason.PROVIDER_ERROR: RunStatus.FAILED,
    RunEndReason.PROVIDER_TIMEOUT: RunStatus.FAILED,
    RunEndReason.PASSENGER_STOPPED: RunStatus.CANCELLED,
    RunEndReason.OPERATOR_TOOK_OVER: RunStatus.CANCELLED,
    RunEndReason.REPLACED_BY_RETRY: RunStatus.CANCELLED,
    RunEndReason.SHUTDOWN: RunStatus.CANCELLED,
    RunEndReason.LEASE_EXPIRED: RunStatus.ABANDONED,
}
_RESULT_STATUS = {
    RunStatus.SUCCEEDED: (MessageStatus.COMPLETE, SummaryStatus.DRAFT),
    RunStatus.FAILED: (MessageStatus.FAILED, SummaryStatus.FAILED),
    RunStatus.CANCELLED: (MessageStatus.INTERRUPTED, SummaryStatus.FAILED),
    RunStatus.ABANDONED: (MessageStatus.INTERRUPTED, SummaryStatus.FAILED),
}

LEASE = timedelta(seconds=15)
SWEEP_EVERY_SECONDS = 10
_SWEEP_BATCH = 50

_WORKER_ID = uuid.uuid4()


class OwnershipLostError(Exception):
    """This worker may no longer write the result of the run. Nothing was saved."""


@dataclass(frozen=True)
class RunOwner:
    """What a worker remembers about its run, to prove later that it is still the owner."""

    run_id: uuid.UUID
    worker_id: uuid.UUID
    fencing_token: int


def _database_clock() -> ColumnElement[datetime]:
    """The time right now. ``now()`` would be the time the transaction started."""
    return func.clock_timestamp(type_=DateTime(timezone=True))


def _new_lease() -> ColumnElement[datetime]:
    return _database_clock() + LEASE


async def start_run(
    session: AsyncSession,
    *,
    message_id: uuid.UUID | None = None,
    summary_id: uuid.UUID | None = None,
) -> RunOwner:
    """Save a new run for one reply or one summary, in the caller's transaction."""
    run = ModelRun(
        message_id=message_id,
        summary_id=summary_id,
        worker_id=_WORKER_ID,
        lease_expires_at=_new_lease(),
    )
    session.add(run)
    await session.flush()  # PostgreSQL chooses the ID and the token
    return RunOwner(run.id, run.worker_id, run.fencing_token)


async def end_run(session: AsyncSession, run: ModelRun, reason: RunEndReason) -> None:
    """End a run together with its reply or summary. Does nothing if it has already ended.

    Lock the run first. Its worker does that with ``owned_run``. Anybody else, such as an operator
    who takes over, uses ``lock_case`` and ``lock_model_run`` and needs no ownership.
    """
    if run.status is not RunStatus.RUNNING:
        return
    run.status, run.end_reason, run.lease_expires_at = _RUN_STATUS[reason], reason, None
    reply_status, summary_status = _RESULT_STATUS[run.status]
    if run.message_id is not None:
        (await session.get_one(Message, run.message_id)).status = reply_status
    else:
        (await session.get_one(Summary, run.summary_id)).status = summary_status


@asynccontextmanager
async def owned_run(
    session: AsyncSession, owner: RunOwner, *, case_id: uuid.UUID | None = None
) -> AsyncIterator[ModelRun]:
    """One transaction in which the worker owns the run. Renews the lease unless the run ends.

    Pass ``case_id`` to lock the case as well, if you also change it.
    """
    try:
        async with session.begin():
            if case_id is not None:
                await lock_case(session, case_id)
            run = await lock_model_run(session, owner.run_id)
            # A statement of its own. In one statement, PostgreSQL could check the lease, wait for
            # the lock, and then go on although the lease has expired.
            is_owner = select(ModelRun.id).where(
                ModelRun.id == owner.run_id,
                ModelRun.worker_id == owner.worker_id,
                ModelRun.fencing_token == owner.fencing_token,
                ModelRun.status == RunStatus.RUNNING,
                ModelRun.lease_expires_at > _database_clock(),
            )
            if await session.scalar(is_owner) is None:
                raise OwnershipLostError
            yield run
            if run.status is RunStatus.RUNNING:
                run.lease_expires_at = _new_lease()
    except DBAPIError as error:
        # The lease ran out between the check above and the write.
        if broken_rule(error) in RUN_LOST_RULES:
            raise OwnershipLostError from None
        raise


async def end_expired_runs(sessions: async_sessionmaker[AsyncSession]) -> int:
    """End every run whose worker is gone, and return how many there were."""
    query = (
        select(ModelRun.id, func.coalesce(Message.case_id, Summary.case_id))
        .outerjoin(Message, Message.id == ModelRun.message_id)
        .outerjoin(Summary, Summary.id == ModelRun.summary_id)
        .where(ModelRun.status == RunStatus.RUNNING, ModelRun.lease_expires_at <= _database_clock())
        .order_by(ModelRun.lease_expires_at)
        .limit(_SWEEP_BATCH)
    )
    async with sessions() as session, session.begin():
        expired = (await session.execute(query)).all()

    ended = 0
    for run_id, case_id in expired:
        try:
            ended += await _end_abandoned(sessions, run_id, case_id)
        except Exception:
            logger.exception("Could not end AI run %s. The next sweep will try again", run_id)
    return ended


async def _end_abandoned(
    sessions: async_sessionmaker[AsyncSession], run_id: uuid.UUID, case_id: uuid.UUID
) -> bool:
    async with sessions() as session, session.begin():
        await lock_case(session, case_id)
        run = await lock_model_run(session, run_id)
        # Its worker or another sweep may have been faster. An expired lease is never renewed.
        if run.status is not RunStatus.RUNNING:
            return False
        await end_run(session, run, RunEndReason.LEASE_EXPIRED)
    logger.warning("Ended AI run %s, because its lease had expired", run_id)
    return True


async def sweep_expired_runs(sessions: async_sessionmaker[AsyncSession]) -> None:
    """Runs in every web process, from its start until it stops."""
    while True:
        try:
            await end_expired_runs(sessions)
        except Exception:
            logger.exception("The sweep for expired AI runs failed and will try again")
        await asyncio.sleep(SWEEP_EVERY_SECONDS)
