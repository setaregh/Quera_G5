"""Log lines that name the request and never contain personal data.

Database and validation errors quote the data that caused them, such as a chat message. Their text
is therefore replaced by the facts that help to find the cause. Use ``logging.getLogger(__name__)``
and pass IDs, never names, message text or tokens.
"""

import json
import logging
import sys
import traceback
from datetime import UTC, datetime
from types import TracebackType

from app.core.config import Environment
from app.core.request_context import current_request_id

type ExceptionInfo = (
    tuple[type[BaseException], BaseException, TracebackType | None] | tuple[None, None, None]
)

LIBRARIES_THAT_QUOTE_DATA = ("asyncpg", "sqlalchemy", "pydantic", "pydantic_core", "fastapi")


def describe(error: BaseException) -> str:
    """Name an error. Its own text is left out if it may quote data."""
    name = type(error).__name__
    if type(error).__module__.partition(".")[0] not in LIBRARIES_THAT_QUOTE_DATA:
        return f"{name}: {error}"
    facts = {
        key: getattr(error, key, None) for key in ("sqlstate", "constraint_name", "table_name")
    }
    known = ", ".join(f"{key}={value}" for key, value in facts.items() if value)
    return f"{name} ({known or 'text left out'})"


def describe_chain(error: BaseException) -> str:
    """The error and what caused it, with the lines of code but without any values."""
    parts = []
    current: BaseException | None = error
    while current is not None:
        frames = "".join(traceback.format_tb(current.__traceback__)).rstrip()
        parts.append(f"{describe(current)}\n{frames}".rstrip())
        current = current.__cause__ or (
            None if current.__suppress_context__ else current.__context__
        )
    return "\ncaused by ".join(parts)


class SafeFormatter(logging.Formatter):
    def formatException(self, ei: ExceptionInfo) -> str:  # noqa: N802  logging defines this name
        return describe_chain(ei[1]) if ei[1] else ""


class TextFormatter(SafeFormatter):
    """For people, in development."""

    def format(self, record: logging.LogRecord) -> str:
        duration = getattr(record, "duration_ms", None)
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
        if (duration := getattr(record, "duration_ms", None)) is not None:
            entry["duration_ms"] = duration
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
