"""A stand-in that writes summaries without internet or key."""

import asyncio
from collections.abc import AsyncIterator, Sequence

from app.core.config import AssistantMode, WebSettings
from app.modules.chat.model import ChatModel, ModelMessage, create_model


class MockSummaryModel:
    """Repeats what the passenger said. Sends four pieces in four seconds, like ``MockModel``."""

    def __init__(self, seconds_per_piece: float = 1) -> None:
        self._seconds_per_piece = seconds_per_piece

    async def stream(self, messages: Sequence[ModelMessage]) -> AsyncIterator[str]:
        said = [
            line.partition(": ")[2]
            for line in messages[-1]["content"].splitlines()
            if line.startswith("مسافر: ")
        ]
        details = said[0] if len(said) == 1 else f"{said[0]} پیام آخر: {said[-1]}"
        for piece in (
            f"1. {details}",
            "\n2. نشانۀ خاص وسیله هنوز تأیید نشده است.",
            "\n3. زیر یا داخل وسیله ",
            "چه نشانه‌ای هست؟",
        ):
            await asyncio.sleep(self._seconds_per_piece)
            yield piece


def create_summary_model(settings: WebSettings) -> ChatModel:
    if settings.ai_mode is AssistantMode.MOCK:
        return MockSummaryModel()
    return create_model(settings)
