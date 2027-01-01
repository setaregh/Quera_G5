"""Reads one answer of the model, whoever needs it: a reply in the chat, or a summary."""

import asyncio
import logging
import time
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager

from app.db.enums import RunEndReason
from app.models import ModelRun
from app.modules.chat.model import ChatModel, ModelError, ModelMessage, ModelTimeoutError
from app.modules.chat.tokens import count_request_tokens, count_tokens

logger = logging.getLogger(__name__)

ANSWER_SECONDS = 60
# A third of the lease, so that one slow write does not lose it.
RENEW_EVERY_SECONDS = 5


class Answer:
    """What has arrived from the model so far, and when."""

    def __init__(self, prompt: Sequence[ModelMessage]) -> None:
        self.text = ""
        self.input_tokens = count_request_tokens(part["content"] for part in prompt)
        self._started_at = time.perf_counter()
        self._first_text_ms: int | None = None
        self._ended: asyncio.Future[RunEndReason] = asyncio.get_running_loop().create_future()

    async def ended_within(self, seconds: float) -> RunEndReason | None:
        """How the model ended, or None if it is still writing after that time."""
        await asyncio.wait({self._ended}, timeout=seconds)
        return self._ended.result() if self._ended.done() else None

    def measure(self, run: ModelRun) -> None:
        run.first_token_ms = self._first_text_ms
        run.total_ms = self._elapsed_ms()
        run.input_tokens = self.input_tokens
        run.output_tokens = count_tokens(self.text)

    def __str__(self) -> str:
        """For the log. Never the text itself."""
        return (
            f"first text after {self._first_text_ms} ms, total {self._elapsed_ms()} ms, "
            f"{self.input_tokens} input and {count_tokens(self.text)} output tokens"
        )

    async def read(self, model: ChatModel, prompt: Sequence[ModelMessage]) -> None:
        reason = RunEndReason.PROVIDER_ERROR
        try:
            async with asyncio.timeout(ANSWER_SECONDS):
                async for piece in model.stream(prompt):
                    # PostgreSQL cannot store this character.
                    self.text += piece.replace("\x00", "")
                    if self._first_text_ms is None and self.text:
                        self._first_text_ms = self._elapsed_ms()
            if self.text.strip():
                reason = RunEndReason.COMPLETED
        except (TimeoutError, ModelTimeoutError):
            reason = RunEndReason.PROVIDER_TIMEOUT
        except ModelError as error:
            logger.warning("The model failed: %s", error)
        except Exception:
            logger.exception("The model failed")
        self._ended.set_result(reason)

    def _elapsed_ms(self) -> int:
        return round((time.perf_counter() - self._started_at) * 1000)


@asynccontextmanager
async def asking(model: ChatModel, prompt: Sequence[ModelMessage]) -> AsyncIterator[Answer]:
    """Ask the model, and let it write while the block runs. Leaving the block stops it."""
    answer = Answer(prompt)
    reader = asyncio.create_task(answer.read(model, prompt))
    try:
        yield answer
    finally:
        reader.cancel()
        await asyncio.gather(reader, return_exceptions=True)  # closes the connection to the model
