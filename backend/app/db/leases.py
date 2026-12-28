"""Only one worker may write the result of an AI call, for as long as its lease lasts.

A worker that hangs or loses its connection cannot know that others have given up on it. Every
write therefore goes through ``owned_run``, which checks the lease first and renews it::

    async with owned_run(session, owner) as run:
        reply.content += next_piece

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
from typing import Self

from sqlalchemy import ColumnElement, DateTime, func, select, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.enums import MessageStatus, RunEndReason, RunStatus, SummaryStatus
from app.db.locks import lock_case, lock_model_run
from app.db.rules import broken_rule
from app.models import Message, ModelRun, Summary

logger = logging.getLogger(__name__)

LEASE = timedelta(seconds=15)
SWEEP_EVERY_SECONDS = 10
SWEEP_BATCH = 50

_LOST_RULES = ("tr_model_runs_expired_lease_is_lost", "tr_model_runs_ended_is_final")


class OwnershipLostError(Exception):
    """This worker may no longer write the result of the run. Nothing was saved."""


@dataclass(frozen=True)
class RunOwner:
    """What a worker remembers about its run, to prove later that it is still the owner."""

    run_id: uuid.UUID
    worker_id: uuid.UUID
    fencing_token: int

    @classmethod
    def of(cls, run: ModelRun) -> Self:
        """Call it after the run was saved, because PostgreSQL chooses the token."""
        return cls(run.id, run.worker_id, run.fencing_token)


def database_clock() -> ColumnElement[datetime]:
    """The time right now. ``now()`` would be the time the transaction started."""
    return func.clock_timestamp(type_=DateTime(timezone=True))


def new_lease() -> ColumnElement[datetime]:
    return database_clock() + LEASE


def end_run(run: ModelRun, status: RunStatus, reason: RunEndReason) -> None:
    run.status, run.end_reason, run.lease_expires_at = status, reason, None


@asynccontextmanager
async def owned_run(
    session: AsyncSession, owner: RunOwner, *, case_id: uuid.UUID | None = None
) -> AsyncIterator[ModelRun]:
    """One transaction in which the worker owns the run. Renews the lease unless the run ends.

    Pass ``case_id`` to also lock the case, which the last write of a reply needs.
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
                ModelRun.lease_expires_at > database_clock(),
            )
            if await session.scalar(is_owner) is None:
                raise OwnershipLostError
            yield run
            if run.status is RunStatus.RUNNING:
                run.lease_expires_at = new_lease()
    except DBAPIError as error:
        # The lease ran out between the check above and the write.
        if broken_rule(error) in _LOST_RULES:
            raise OwnershipLostError from None
        raise


async def end_expired_runs(sessions: async_sessionmaker[AsyncSession]) -> int:
    """End every run whose worker is gone, and return how many there were."""
    has_expired = (
        ModelRun.status == RunStatus.RUNNING,
        ModelRun.lease_expires_at <= database_clock(),
    )
    ended = 0
    async with sessions() as session:
        async with session.begin():
            query = (
                select(ModelRun.id, func.coalesce(Message.case_id, Summary.case_id))
                .outerjoin(Message, Message.id == ModelRun.message_id)
                .outerjoin(Summary, Summary.id == ModelRun.summary_id)
                .where(*has_expired)
                .order_by(ModelRun.lease_expires_at)
                .limit(SWEEP_BATCH)
            )
            expired = (await session.execute(query)).all()

        for run_id, case_id in expired:
            async with session.begin():
                await lock_case(session, case_id)
                run = await lock_model_run(session, run_id)
                # Its worker or another sweep may have been faster.
                check = select(ModelRun.id).where(ModelRun.id == run_id, *has_expired)
                if await session.scalar(check) is None:
                    continue
                end_run(run, RunStatus.ABANDONED, RunEndReason.LEASE_EXPIRED)
                if run.message_id is not None:
                    await session.execute(
                        update(Message)
                        .where(
                            Message.id == run.message_id, Message.status == MessageStatus.STREAMING
                        )
                        .values(status=MessageStatus.INTERRUPTED)
                    )
                else:
                    await session.execute(
                        update(Summary)
                        .where(
                            Summary.id == run.summary_id, Summary.status == SummaryStatus.GENERATING
                        )
                        .values(status=SummaryStatus.FAILED)
                    )
            ended += 1
            logger.warning("Ended AI run %s, because its lease had expired", run_id)
    return ended


async def sweep_expired_runs(sessions: async_sessionmaker[AsyncSession]) -> None:
    """Runs in every web process, from its start until it stops."""
    while True:
        try:
            await end_expired_runs(sessions)
        except Exception:
            # Without this, one lost connection would end the sweep until the next restart.
            logger.exception("The sweep for expired AI runs failed and will try again")
        await asyncio.sleep(SWEEP_EVERY_SECONDS)
