"""What the model is asked for a summary, and how its answer is read."""

from __future__ import annotations

import pytest

from app.db.enums import MessageStatus, SenderType
from app.models import Message
from app.modules.chat.tokens import count_request_tokens
from app.modules.summaries.model import MockSummaryModel
from app.modules.summaries.prompt import MAX_INPUT_TOKENS, SYSTEM_PROMPT, build_prompt, read_answer

REPORT = "کیس مشکی هندزفری‌ام روی صندلی عقب جا مونده. یه بند پارچه‌ای کوتاه هم داره."
CORRECTION = "عکسش رو پیدا کردم. رنگ کیس رو اشتباه گفتم، سرمه‌ایه."


def said(text: str, sender: str = "passenger", status: str = "complete") -> Message:
    return Message(sender_type=SenderType(sender), content=text, status=MessageStatus(status))


def tokens(chat: list[Message]) -> int:
    return count_request_tokens(part["content"] for part in build_prompt(chat))


def test_short_chat_is_sent_whole_and_without_unfinished_replies() -> None:
    chat = [
        said(REPORT),
        said("کجا نشسته", "assistant", "interrupted"),
        said("کارشناس پرونده را پذیرفت.", "system"),
        said("نشانه‌ای دارد؟", "operator"),
        said("بله\nیک برچسب"),
    ]
    system, transcript = build_prompt(chat)
    assert system == {"role": "system", "content": SYSTEM_PROMPT}
    assert transcript["content"].splitlines() == [
        f"مسافر: {REPORT}",
        "کارشناس: نشانه‌ای دارد؟",
        "مسافر: بله یک برچسب",
    ]


def test_long_chat_keeps_the_strap_and_the_corrected_colour() -> None:
    filler = [said(f"پیام شمارۀ {number} دربارۀ مسیر و زمان سفر من بود.") for number in range(40)]
    chat = [said(REPORT), *filler, said(CORRECTION)]
    assert count_request_tokens(message.content for message in chat) > MAX_INPUT_TOKENS
    transcript = build_prompt(chat)[1]["content"]
    assert tokens(chat) <= MAX_INPUT_TOKENS
    assert "بند پارچه‌ای" in transcript
    assert "سرمه‌ایه" in transcript
    assert "شمارۀ 39" in transcript
    assert "شمارۀ 0 " not in transcript


@pytest.mark.parametrize("first", ["کوتاه", "کلمه " * 800])
@pytest.mark.parametrize("last", [None, "آبی", "حرف! " * 800])
def test_no_chat_is_ever_too_long(first: str, last: str | None) -> None:
    chat = [said(first)] + ([said(f"{last} پایان")] if last else [])
    assert tokens(chat) <= MAX_INPUT_TOKENS
    if last:
        assert build_prompt(chat)[1]["content"].endswith("پایان")


@pytest.mark.parametrize(
    "answer",
    [
        "1. کیس سرمه‌ای\n2. جای دقیق\n3. زیرش چیست؟",
        "**1) مشخصات وسیله:** کیس سرمه‌ای\n\n- نکات مبهم: جای دقیق\n\nسؤال بعدی: زیرش چیست؟\n",  # noqa: RUF001
        "کیس سرمه‌ای\nجای دقیق\nزیرش\nچیست؟",  # noqa: RUF001
    ],
    ids=["numbered", "with labels", "plain"],
)
def test_three_parts_are_found_however_the_model_formats_them(answer: str) -> None:
    assert read_answer(answer) == ("کیس سرمه‌ای", "جای دقیق", "زیرش چیست؟")


@pytest.mark.parametrize("answer", ["", "فقط یک خط", "1. کیس\n2. \n3. رنگش؟"])
def test_answer_without_all_parts_is_no_summary(answer: str) -> None:
    assert read_answer(answer) is None


async def test_mock_model_writes_a_complete_summary() -> None:
    prompt = build_prompt([said(REPORT), said(CORRECTION)])
    text = "".join([piece async for piece in MockSummaryModel(0).stream(prompt)])
    summary = read_answer(text)
    assert summary is not None
    assert REPORT in summary.item_details
    assert CORRECTION in summary.item_details
