"""Asks the model from ``.env`` once, to check its address, key and name.

    uv run python -m scripts.try_model

With ``AI_MODE=live`` it uses a little of the credit. The message is made up. Needs no database.
"""

import asyncio
import time

from app.core.cli import CommandError, run_command
from app.core.config import WebSettings, load_web_settings
from app.db.enums import MessageStatus, SenderType
from app.models import Message
from app.modules.chat.model import ModelError, create_model
from app.modules.chat.prompt import build_prompt as chat_prompt
from app.modules.summaries.model import create_summary_model
from app.modules.summaries.prompt import build_prompt as summary_prompt
from app.modules.summaries.prompt import read_answer

REPORT = "کیس مشکی هندزفری من روی صندلی عقب جا مانده است. یک بند پارچه‌ای کوتاه هم دارد."


async def ask(settings: WebSettings) -> None:
    chat = [
        Message(sender_type=SenderType.PASSENGER, content=REPORT, status=MessageStatus.COMPLETE)
    ]
    for name, model, prompt in (
        ("Reply", create_model(settings), chat_prompt(chat)),
        ("Summary", create_summary_model(settings), summary_prompt(chat)),
    ):
        started = time.perf_counter()
        first = None
        answer = ""
        async for piece in model.stream(prompt):
            first = first or time.perf_counter() - started
            answer += piece
        total = time.perf_counter() - started
        print(f"{name}: first text after {first or 0:.1f} s, total {total:.1f} s\n{answer}\n")
    if read_answer(answer) is None:
        raise CommandError("The summary does not have all three parts.")


def main() -> None:
    settings = load_web_settings()
    print(f"Mode: {settings.ai_mode}\n")
    try:
        asyncio.run(ask(settings))
    except ModelError as error:
        raise CommandError(f"The model did not answer completely. {error}") from None


if __name__ == "__main__":
    run_command(main)
