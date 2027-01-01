"""The model, its prompt and the token count. None of this needs a database or the internet."""

from __future__ import annotations

import json
import time
import uuid

import httpx
import pytest

from app.core.config import ConfigurationError, load_web_settings
from app.db.enums import MessageStatus, SenderType
from app.models import Message
from app.modules.chat import prompt
from app.modules.chat.events import already_received
from app.modules.chat.model import (
    MockModel,
    ModelError,
    ModelMessage,
    ModelTimeoutError,
    OpenAICompatibleModel,
    create_model,
)
from app.modules.chat.tokens import count_request_tokens, count_tokens

QUESTION: list[ModelMessage] = [{"role": "user", "content": "My bag is gone"}]
REPLY_ID = uuid.uuid4()


def said(sender: SenderType, text: str, status: str = "complete") -> Message:
    return Message(sender_type=sender, content=text, status=MessageStatus(status))


def chunk(text: str | None, finish_reason: str | None = None) -> str:
    choice = {"delta": {"content": text}, "finish_reason": finish_reason}
    return f"data: {json.dumps({'choices': [choice]})}\n\n"


async def ask(
    answer: httpx.Response | Exception, *, disable_thinking: bool = False
) -> tuple[str, list[httpx.Request]]:
    requests: list[httpx.Request] = []

    def provider(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if isinstance(answer, Exception):
            raise answer
        return answer

    model = OpenAICompatibleModel(
        "https://ai.test/v1/",
        "the key",
        "small-model",
        disable_thinking=disable_thinking,
        transport=httpx.MockTransport(provider),
    )
    return "".join([piece async for piece in model.stream(QUESTION)]), requests


def test_tokens_are_counted_as_in_the_course() -> None:
    assert count_tokens("") == 0
    assert count_tokens("cat") == count_tokens("cats") == 1
    assert count_tokens("hello, world!") == 2 + 1 + 2 + 1
    assert count_request_tokens(["cat", "hello"]) == 3 + (4 + 1) + (4 + 2)


async def test_mock_model_sends_four_pieces_at_a_steady_pace() -> None:
    started = time.perf_counter()
    pieces = [piece async for piece in MockModel(seconds_per_piece=0.05).stream(QUESTION)]
    assert len(pieces) == 4
    assert time.perf_counter() - started >= 0.19


async def test_provider_receives_the_chat_and_its_pieces_are_joined() -> None:
    body = ": comment\n\n" + chunk("What ") + chunk(None) + chunk("colour?") + chunk(None, "stop")
    text, (request,) = await ask(httpx.Response(200, text=body + "data: [DONE]\n\n"))
    assert text == "What colour?"
    assert str(request.url) == "https://ai.test/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer the key"
    sent = json.loads(request.content)
    assert (sent["model"], sent["stream"], sent["messages"]) == ("small-model", True, QUESTION)


async def test_thinking_is_turned_off_only_where_the_provider_knows_it() -> None:
    answer = chunk("Hi", "stop")
    _, (plain,) = await ask(httpx.Response(200, text=answer))
    _, (without,) = await ask(httpx.Response(200, text=answer), disable_thinking=True)
    assert "thinking" not in json.loads(plain.content)
    assert json.loads(without.content)["thinking"] == {"type": "disabled"}


@pytest.mark.parametrize(
    "answer",
    [
        httpx.Response(401, text="wrong key"),
        httpx.Response(200, text=chunk("half an ans")),
        httpx.Response(200, text=chunk("too long", "length")),
        httpx.Response(200, text="data: not json\n\n"),
        httpx.ConnectError("no internet"),
    ],
    ids=["refused", "cut off", "too long", "unreadable", "unreachable"],
)
async def test_answer_that_is_not_complete_is_an_error(answer: httpx.Response | Exception) -> None:
    with pytest.raises(ModelError):
        await ask(answer)


async def test_slow_provider_is_a_timeout() -> None:
    with pytest.raises(ModelTimeoutError):
        await ask(httpx.ReadTimeout("slow"))


def test_prompt_holds_only_finished_messages_of_the_chat() -> None:
    built = prompt.build_prompt(
        [
            said(SenderType.PASSENGER, "black case"),
            said(SenderType.ASSISTANT, "half an ans", "interrupted"),
            said(SenderType.SYSTEM, "An operator accepted"),
            said(SenderType.ASSISTANT, "any mark?"),
            said(SenderType.PASSENGER, "it is navy blue"),
        ]
    )
    assert [part["role"] for part in built] == ["system", "user", "assistant", "user"]
    assert [part["content"] for part in built[1:]] == ["black case", "any mark?", "it is navy blue"]


def test_long_chat_keeps_the_report_and_the_newest_messages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    system = count_request_tokens([prompt.SYSTEM_PROMPT])
    monkeypatch.setattr(prompt, "MAX_INPUT_TOKENS", system + 40)
    chat = [said(SenderType.PASSENGER, "first report")]
    chat += [said(SenderType.PASSENGER, f"word word word {number}") for number in range(20)]
    texts = [part["content"] for part in prompt.build_prompt(chat)]
    assert texts[1] == "first report"
    assert texts[-1] == "word word word 19"
    assert "word word word 0" not in texts
    assert count_request_tokens(texts) <= system + 40


@pytest.mark.parametrize("event_id", [None, "", "x", ":5", "other:5", "{id}:", "{id}:-1", "{id}:²"])
def test_unusable_position_starts_from_the_beginning(event_id: str | None) -> None:
    event_id = event_id and event_id.replace("{id}", str(REPLY_ID))
    assert already_received(event_id, REPLY_ID) == 0


@pytest.mark.usefixtures("required_settings")
def test_live_mode_needs_a_key_and_a_model(monkeypatch: pytest.MonkeyPatch) -> None:
    assert isinstance(create_model(load_web_settings(env_file=None)), MockModel)
    monkeypatch.setenv("AI_MODE", "live")
    with pytest.raises(ConfigurationError, match="AI_API_KEY and AI_MODEL"):
        load_web_settings(env_file=None)
    monkeypatch.setenv("AI_API_KEY", "a secret key")
    monkeypatch.setenv("AI_MODEL", "small-model")
    assert isinstance(create_model(load_web_settings(env_file=None)), OpenAICompatibleModel)
