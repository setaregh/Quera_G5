"""Writes one reply in the background, so that losing the browser does not end it."""

import asyncio
import logging
import time
from collections.abc import Sequence
from contextlib import suppress
from dataclasses import dataclass, field

from sqlalchemy import func, select

from app.db.engine import Database
from app.db.enums import RunEndReason
from app.db.leases import OwnershipLostError, end_run, owned_run
from app.models import Message, ModelRun
from app.modules.chat.model import ChatModel, ModelError, ModelMessage, ModelTimeoutError
from app.modules.chat.service import ReplyJob
from app.modules.chat.tokens import count_request_tokens, count_tokens

logger = logging.getLogger(__name__)

SAVE_EVERY_SECONDS = 0.25
RENEW_EVERY_SECONDS = 5
REPLY_SECONDS = 60


@dataclass
class _Answer:
    """What has arrived from the model, and when."""

    input_tokens: int
    started_at: float = field(default_factory=time.perf_counter)
    text: str = ""
    first_text_ms: int | None = None

    def elapsed_ms(self) -> int:
        return round((time.perf_counter() - self.started_at) * 1000)


async def write_reply(database: Database, model: ChatModel, job: ReplyJob) -> None:
    answer = _Answer(count_request_tokens(part["content"] for part in job.prompt))
    reader = asyncio.create_task(_read(model, job.prompt, answer))
    try:
        reason = await _save_while_reading(database, job, answer, reader)
        await _save(database, job, answer, reason)
        outcome = reason.value
    except OwnershipLostError:
        # Stopped by the passenger, by an operator who accepted, or by a newer question.
        outcome = "ended by someone else"
    except asyncio.CancelledError:
        with suppress(OwnershipLostError):
            await _save(database, job, answer, RunEndReason.SHUTDOWN)
        raise
    finally:
        reader.cancel()
        await asyncio.gather(reader, return_exceptions=True)  # closes the connection to the model
    await _log(database, job, answer, outcome)


async def _read(model: ChatModel, prompt: Sequence[ModelMessage], answer: _Answer) -> None:
    async with asyncio.timeout(REPLY_SECONDS):
        async for piece in model.stream(prompt):
            # PostgreSQL cannot store this character.
            answer.text += piece.replace("\x00", "")
            if answer.first_text_ms is None and answer.text:
                answer.first_text_ms = answer.elapsed_ms()


async def _save_while_reading(
    database: Database, job: ReplyJob, answer: _Answer, reader: asyncio.Task[None]
) -> RunEndReason:
    """Save new text a few times per second, and say how the model ended."""
    saved, saved_at = 0, time.perf_counter()
    while not (await asyncio.wait({reader}, timeout=SAVE_EVERY_SECONDS))[0]:
        silent_for = time.perf_counter() - saved_at
        if len(answer.text) > saved or silent_for >= RENEW_EVERY_SECONDS:
            saved = await _save(database, job, answer)
            saved_at = time.perf_counter()
    try:
        reader.result()
    except (TimeoutError, ModelTimeoutError):
        return RunEndReason.PROVIDER_TIMEOUT
    except ModelError as error:
        logger.warning("The model failed in reply %s: %s", job.reply_id, error)
        return RunEndReason.PROVIDER_ERROR
    except Exception:
        logger.exception("The model failed in reply %s", job.reply_id)
        return RunEndReason.PROVIDER_ERROR
    return RunEndReason.COMPLETED if answer.text.strip() else RunEndReason.PROVIDER_ERROR


async def _save(
    database: Database, job: ReplyJob, answer: _Answer, reason: RunEndReason | None = None
) -> int:
    """Save all text so far, and end the run if there is a reason. Returns the saved length."""
    text = answer.text
    async with database.background_sessions() as session, owned_run(session, job.owner) as run:
        (await session.get_one(Message, job.reply_id)).content = text
        run.first_token_ms = answer.first_text_ms
        run.total_ms = answer.elapsed_ms()
        run.input_tokens = answer.input_tokens
        run.output_tokens = count_tokens(text)
        if reason is not None:
            await end_run(session, run, reason)
    return len(text)


async def _log(database: Database, job: ReplyJob, answer: _Answer, outcome: str) -> None:
    async with database.background_sessions() as session, session.begin():
        requests = await session.scalar(
            select(func.count())
            .select_from(ModelRun)
            .join(Message, Message.id == ModelRun.message_id)
            .where(Message.case_id == job.case_id)
        )
    logger.info(
        "AI reply %s in case %s: %s, first text after %s ms, total %s ms, "
        "%s input and %s output tokens, %s requests in this chat",
        job.reply_id,
        job.case_id,
        outcome,
        answer.first_text_ms,
        answer.elapsed_ms(),
        answer.input_tokens,
        count_tokens(answer.text),
        requests,
    )
