"""Log lines that name the request and never contain personal data.

Many errors quote the data that caused them, such as a chat message. Only our own errors therefore
keep their text. Use ``logging.getLogger(__name__)`` and pass IDs, never names, message text or
tokens.
"""

import json
import logging
import sys
import traceback
from collections.abc import Iterator
from datetime import UTC, datetime
from types import TracebackType

from app.core.config import Environment
from app.core.request_context import DURATION, current_request_id

type ExceptionInfo = (
    tuple[type[BaseException], BaseException, TracebackType | None] | tuple[None, None, None]
)


def describe(error: BaseException) -> str:
    """Name an error. Only our own errors keep their text, because any other may quote data."""
    name = type(error).__name__
    if type(error).__module__.partition(".")[0] == "app":
        return f"{name}: {error}"
    facts = {
        key: getattr(error, key, None) for key in ("sqlstate", "constraint_name", "table_name")
    }
    known = ", ".join(f"{key}={value}" for key, value in facts.items() if value)
    return f"{name} ({known or 'text left out'})"


def describe_chain(error: BaseException) -> str:
    """The error and what caused it, with the lines of code but without any values."""
    seen: set[int] = set()

    def lines(error: BaseException, relation: str = "") -> Iterator[str]:
        if id(error) in seen:  # an error taken out of a group has that group as its context
            return
        seen.add(id(error))
        yield f"{relation}{describe(error)}"
        yield from (frame.rstrip() for frame in traceback.format_tb(error.__traceback__))
        if isinstance(error, BaseExceptionGroup):
            for inner in error.exceptions:
                yield from lines(inner, "contains ")
        cause = error.__cause__ or (None if error.__suppress_context__ else error.__context__)
        if cause is not None:
            yield from lines(cause, "caused by ")

    return "\n".join(lines(error))


class SafeFormatter(logging.Formatter):
    def formatException(self, ei: ExceptionInfo) -> str:  # noqa: N802  logging defines this name
        return describe_chain(ei[1]) if ei[1] else ""


class TextFormatter(SafeFormatter):
    """For people, in development."""

    def format(self, record: logging.LogRecord) -> str:
        duration = getattr(record, DURATION, None)
        record.suffix = "".join(
            (
                f" in {duration} ms" if duration is not None else "",
                f" [{request_id}]" if (request_id := current_request_id.get()) else "",
            )
        )
        return super().format(record)


class JsonFormatter(SafeFormatter):
    """For log tools, in production. One JSON object per line."""

    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, object] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": current_request_id.get(),
        }
        if (duration := getattr(record, DURATION, None)) is not None:
            entry[DURATION] = duration
        if record.exc_info:
            entry["error"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False)


def configure_logging(environment: Environment) -> None:
    """Set up our own loggers. Safe to call more than once."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        JsonFormatter()
        if environment is Environment.PRODUCTION
        else TextFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s%(suffix)s")
    )
    logger = logging.getLogger("app")
    logger.handlers = [handler]
    logger.setLevel(logging.INFO)
    # RequestContextMiddleware writes this line instead, with the request ID.
    logging.getLogger("uvicorn.access").disabled = True
