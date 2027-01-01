"""Writes one reply in the background, so that losing the browser does not end it."""

import asyncio
import logging
import time
from contextlib import suppress

from sqlalchemy import func, select

from app.db.engine import Database
from app.db.enums import RunEndReason
from app.db.leases import OwnershipLostError, end_run, owned_run
from app.models import Message, ModelRun
from app.modules.chat.model import ChatModel
from app.modules.chat.reading import RENEW_EVERY_SECONDS, Answer, asking
from app.modules.chat.service import ReplyJob

logger = logging.getLogger(__name__)

SAVE_EVERY_SECONDS = 0.25


async def write_reply(database: Database, model: ChatModel, job: ReplyJob) -> None:
    async with asking(model, job.prompt) as answer:
        try:
            reason = await _save_while_reading(database, job, answer)
            await _save(database, job, answer, reason)
            outcome = reason.value
        except OwnershipLostError:
            # Stopped by the passenger, by an operator who accepted, or by a newer question.
            outcome = "ended by someone else"
        except asyncio.CancelledError:
            with suppress(OwnershipLostError):
                await _save(database, job, answer, RunEndReason.SHUTDOWN)
            raise
    await _log(database, job, answer, outcome)


async def _save_while_reading(database: Database, job: ReplyJob, answer: Answer) -> RunEndReason:
    """Save new text a few times per second, and say how the model ended."""
    saved, saved_at = 0, time.perf_counter()
    while (reason := await answer.ended_within(SAVE_EVERY_SECONDS)) is None:
        silent_for = time.perf_counter() - saved_at
        if len(answer.text) > saved or silent_for >= RENEW_EVERY_SECONDS:
            saved = await _save(database, job, answer)
            saved_at = time.perf_counter()
    return reason


async def _save(
    database: Database, job: ReplyJob, answer: Answer, reason: RunEndReason | None = None
) -> int:
    """Save all text so far, and end the run if there is a reason. Returns the saved length."""
    text = answer.text
    async with database.background_sessions() as session, owned_run(session, job.owner) as run:
        (await session.get_one(Message, job.reply_id)).content = text
        answer.measure(run)
        if reason is not None:
            await end_run(session, run, reason)
    return len(text)


async def _log(database: Database, job: ReplyJob, answer: Answer, outcome: str) -> None:
    async with database.background_sessions() as session, session.begin():
        requests = await session.scalar(
            select(func.count())
            .select_from(ModelRun)
            .join(Message, Message.id == ModelRun.message_id)
            .where(Message.case_id == job.case_id)
        )
    logger.info(
        "AI reply %s in case %s: %s, %s, %s requests in this chat",
        job.reply_id,
        job.case_id,
        outcome,
        answer,
        requests,
    )
