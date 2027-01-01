"""The AI model behind the assistant: a real one, or a stand-in without internet or key."""

import asyncio
import json
from collections.abc import AsyncIterator, Sequence
from typing import Protocol, TypedDict

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import AssistantMode, WebSettings

# Far more than two sentences need, because some models think first and that counts too.
MAX_ANSWER_TOKENS = 2000
_TIMEOUT = httpx.Timeout(20, connect=10)


class ModelMessage(TypedDict):
    role: str
    content: str


class ModelError(Exception):
    """The model gave no complete answer. The text never quotes the chat."""


class ModelTimeoutError(ModelError):
    """The model did not answer in time."""


class ChatModel(Protocol):
    def stream(self, messages: Sequence[ModelMessage]) -> AsyncIterator[str]:
        """Yield the answer in pieces. Raise ``ModelError`` unless it is complete at the end."""
        ...


class MockModel:
    """Sends one piece per second, so that an answer is complete after four seconds."""

    _ANSWERS = (
        ("ممنون که ", "اطلاع دادید. ", "لطفاً رنگ و ", "نشانۀ خاص وسیله را بگویید."),
        ("متوجه شدم. ", "کجای ماشین ", "نشسته بودید: ", "جلو یا عقب؟"),
        ("ممنون، ثبت شد. ", "اگر نکتۀ دیگری ", "یادتان نیست، ", "می‌توانید کارشناس بخواهید."),
    )

    def __init__(self, seconds_per_piece: float = 1) -> None:
        self._seconds_per_piece = seconds_per_piece

    async def stream(self, messages: Sequence[ModelMessage]) -> AsyncIterator[str]:
        asked = sum(message["role"] == "assistant" for message in messages)
        for piece in self._ANSWERS[min(asked, len(self._ANSWERS) - 1)]:
            await asyncio.sleep(self._seconds_per_piece)
            yield piece


class _Delta(BaseModel):
    content: str | None = None


class _Choice(BaseModel):
    delta: _Delta = _Delta()
    finish_reason: str | None = None


class _Chunk(BaseModel):
    choices: list[_Choice] = []


class OpenAICompatibleModel:
    """Any provider with the OpenAI chat API, such as OpenRouter or Liara."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        name: str,
        *,
        disable_thinking: bool = False,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._url = f"{base_url.rstrip('/')}/chat/completions"
        self._headers = {"Authorization": f"Bearer {api_key}"}
        self._name = name
        self._options = {"thinking": {"type": "disabled"}} if disable_thinking else {}
        self._transport = transport

    async def stream(self, messages: Sequence[ModelMessage]) -> AsyncIterator[str]:
        body = {
            "model": self._name,
            "messages": list(messages),
            "max_tokens": MAX_ANSWER_TOKENS,
            "stream": True,
            **self._options,
        }
        try:
            async with (
                httpx.AsyncClient(
                    headers=self._headers, timeout=_TIMEOUT, transport=self._transport
                ) as client,
                client.stream("POST", self._url, json=body) as response,
            ):
                if response.status_code != httpx.codes.OK:
                    raise ModelError(f"The model answered with status {response.status_code}")
                async for piece in _read_answer(response.aiter_lines()):
                    yield piece
        except httpx.TimeoutException:
            raise ModelTimeoutError("The model took too long") from None
        except httpx.HTTPError as error:
            raise ModelError(f"The connection failed: {type(error).__name__}") from None


async def _read_answer(lines: AsyncIterator[str]) -> AsyncIterator[str]:
    """Text from server-sent events. Only ``finish_reason: stop`` proves that it is complete."""
    finish_reason = None
    async for line in lines:
        if not line.startswith("data:"):
            continue
        data = line.removeprefix("data:").strip()
        if data == "[DONE]":
            break
        try:
            chunk = _Chunk.model_validate(json.loads(data))
        except (ValidationError, ValueError):
            raise ModelError("The model sent something unreadable") from None
        for choice in chunk.choices[:1]:
            finish_reason = choice.finish_reason or finish_reason
            if choice.delta.content:
                yield choice.delta.content
    if finish_reason != "stop":
        raise ModelError(f"The answer is incomplete: {finish_reason or 'cut off'}")


def create_model(settings: WebSettings) -> ChatModel:
    if settings.ai_mode is AssistantMode.MOCK:
        return MockModel()
    return OpenAICompatibleModel(
        settings.ai_base_url,
        settings.ai_api_key.get_secret_value(),
        settings.ai_model,
        disable_thinking=settings.ai_disable_thinking,
    )
