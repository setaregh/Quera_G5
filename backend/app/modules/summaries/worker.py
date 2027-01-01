"""Writes one summary in the background. Nothing of it is shown before it is complete."""

import asyncio
import logging
from contextlib import suppress

from app.db.engine import Database
from app.db.enums import RunEndReason
from app.db.leases import OwnershipLostError, end_run, owned_run
from app.models import Summary
from app.modules.chat.model import ChatModel
from app.modules.chat.reading import RENEW_EVERY_SECONDS, Answer, asking
from app.modules.summaries.prompt import read_answer
from app.modules.summaries.service import SummaryJob

logger = logging.getLogger(__name__)


async def write_summary(database: Database, model: ChatModel, job: SummaryJob) -> None:
    async with asking(model, job.prompt) as answer:
        try:
            while (reason := await answer.ended_within(RENEW_EVERY_SECONDS)) is None:
                async with (
                    database.background_sessions() as session,
                    owned_run(session, job.owner) as run,
                ):
                    answer.measure(run)
            outcome = (await _finish(database, job, answer, reason)).value
        except OwnershipLostError:
            # A newer summary was requested, or the lease ran out.
            outcome = "ended by someone else"
        except asyncio.CancelledError:
            with suppress(OwnershipLostError):
                await _finish(database, job, answer, RunEndReason.SHUTDOWN)
            raise
    logger.info("AI summary %s in case %s: %s, %s", job.summary_id, job.case_id, outcome, answer)


async def _finish(
    database: Database, job: SummaryJob, answer: Answer, reason: RunEndReason
) -> RunEndReason:
    text = read_answer(answer.text) if reason is RunEndReason.COMPLETED else None
    if reason is RunEndReason.COMPLETED and text is None:
        logger.warning("The model left out a part of summary %s", job.summary_id)
        reason = RunEndReason.PROVIDER_ERROR
    async with database.background_sessions() as session, owned_run(session, job.owner) as run:
        answer.measure(run)
        if text is not None:
            summary = await session.get_one(Summary, job.summary_id)
            summary.item_details, summary.open_points, summary.next_question = text
        await end_run(session, run, reason)
    return reason
