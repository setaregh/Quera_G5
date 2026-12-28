"""Gives every request an ID, logs it once, and catches errors that nothing else handled."""

import logging
import time
import uuid
from collections.abc import Mapping
from contextvars import ContextVar

from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger(__name__)

# The field of a log record that holds the milliseconds a request took
DURATION = "duration_ms"

current_request_id: ContextVar[str | None] = ContextVar("current_request_id", default=None)


def error_response(
    status_code: int,
    code: str,
    message: str,
    *,
    headers: Mapping[str, str] | None = None,
    **details: object,
) -> JSONResponse:
    """The one shape that every error answer has."""
    error = {"code": code, "message": message, "request_id": current_request_id.get(), **details}
    return JSONResponse({"error": error}, status_code, headers)


class RequestContextMiddleware:
    """Plain ASGI, because the usual middleware class would hold back streamed answers."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Always our own ID. One sent by the browser could be used to write into the log.
        request_id = uuid.uuid4().hex
        token = current_request_id.set(request_id)
        started_at = time.perf_counter()
        status_code: int | None = None

        async def send_with_id(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        except Exception:
            logger.exception("Unhandled error")
            if status_code is not None:
                # Too late for an error answer. End the connection, without the original error,
                # because the server would print it together with any personal data.
                raise RuntimeError("The answer was cut off by an error") from None
            answer = error_response(500, "internal_error", "Something went wrong on our side.")
            await answer(scope, receive, send_with_id)
        finally:
            logger.info(
                "%s %s %s",
                scope["method"],
                scope["path"],
                status_code or "no answer",
                extra={DURATION: round((time.perf_counter() - started_at) * 1000)},
            )
            current_request_id.reset(token)
