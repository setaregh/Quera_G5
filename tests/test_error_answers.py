"""Every error has one shape, and neither the answer nor the log repeats personal data."""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator, Callable
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import SecretStr
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from sqlalchemy.orm.exc import StaleDataError

from app.core import errors
from app.core.config import WebSettings
from app.core.logging import JsonFormatter
from app.core.schemas import RequestSchema
from app.main import create_app

PRIVATE = "my phone number is 0912"


class LoginRequest(RequestSchema):
    username: str
    password: str


@pytest.fixture
def app() -> FastAPI:
    """The real application without its database, plus one route for each kind of failure."""
    settings = WebSettings(
        _env_file=None, db_password=SecretStr("x" * 16), jwt_secret=SecretStr("x" * 32)
    )
    app = create_app(settings)

    def failing_route(path: str, error: Exception) -> None:
        async def route() -> None:
            raise error

        app.get(path)(route)

    failing_route("/bug", RuntimeError("a bug"))
    failing_route("/stale", StaleDataError())
    failing_route("/pool", PoolTimeoutError())
    failing_route("/offline", ConnectionRefusedError())
    failing_route("/no-answer", TimeoutError())
    failing_route("/full", asyncpg.TooManyConnectionsError())
    failing_route("/starting", asyncpg.CannotConnectNowError())
    failing_route("/driver-bug", asyncpg.InvalidPasswordError())
    for name in ("Unauthorized", "Forbidden", "NotFound", "Conflict", "Unavailable"):
        failing_route(f"/{name}", getattr(errors, f"{name}Error")("some_code", "Some text."))

    @app.post("/login")
    async def login(_request: LoginRequest) -> None: ...

    @app.get("/stream")
    async def stream() -> StreamingResponse:
        async def pieces() -> AsyncIterator[str]:
            yield "first piece"
            raise RuntimeError(PRIVATE)

        return StreamingResponse(pieces())

    return app


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.mark.parametrize(
    ("path", "status", "code"),
    [
        ("/Unauthorized", 401, "some_code"),
        ("/Forbidden", 403, "some_code"),
        ("/NotFound", 404, "some_code"),
        ("/Conflict", 409, "some_code"),
        ("/Unavailable", 503, "some_code"),
        ("/stale", 409, "outdated_version"),
        ("/pool", 503, "busy"),
        ("/offline", 503, "database_unavailable"),
        ("/no-answer", 503, "database_unavailable"),
        ("/full", 503, "database_unavailable"),
        ("/starting", 503, "database_unavailable"),
        ("/driver-bug", 500, "internal_error"),
        ("/bug", 500, "internal_error"),
        ("/no-such-address", 404, "not_found"),
        ("/login", 405, "method_not_allowed"),
    ],
)
async def test_every_error_has_the_same_shape(
    client: httpx.AsyncClient, path: str, status: int, code: str
) -> None:
    answer = await client.get(path)

    error = answer.json()["error"]
    assert (answer.status_code, error["code"]) == (status, code)
    assert set(error) == {"code", "message", "request_id"}
    assert error["request_id"] == answer.headers["X-Request-ID"]
    assert ("Retry-After" in answer.headers) == (status == 503)


async def test_request_id_is_new_each_time_and_never_taken_from_the_browser(
    client: httpx.AsyncClient,
) -> None:
    answers = [
        await client.get("/bug", headers={"X-Request-ID": "chosen-by-browser"}) for _ in range(2)
    ]

    ids = {answer.headers["X-Request-ID"] for answer in answers}
    assert len(ids) == 2
    assert "chosen-by-browser" not in ids


async def test_invalid_request_names_the_fields_but_not_the_values(
    client: httpx.AsyncClient,
) -> None:
    answer = await client.post(
        "/login", json={"username": 5, "password": ["secret-password"], "role": "operator"}
    )

    assert answer.status_code == 422
    fields = {field["field"] for field in answer.json()["error"]["fields"]}
    assert fields == {"body.username", "body.password", "body.role"}
    assert "secret-password" not in answer.text


async def test_unexpected_error_is_logged_but_not_explained(
    client: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    answer = await client.get("/bug")

    assert "a bug" not in answer.text
    (record,) = [record for record in caplog.records if record.levelno == logging.ERROR]
    assert record.exc_info
    assert str(record.exc_info[1]) == "a bug"


async def test_error_in_the_middle_of_a_stream_ends_it_without_the_reason(
    client: httpx.AsyncClient,
) -> None:
    """The web server prints whatever error reaches it, so the original one must not."""
    with pytest.raises(RuntimeError, match="cut off") as caught:
        await client.get("/stream")

    assert PRIVATE not in str(caught.value)
    assert caught.value.__suppress_context__


# The log


def log_line(error: BaseException) -> dict[str, Any]:
    """Write one error the way production does."""
    try:
        raise error
    except type(error) as raised:
        info = (type(raised), raised, raised.__traceback__)
    record = logging.LogRecord("app.test", logging.ERROR, __file__, 1, "Failed", None, info)
    line: dict[str, Any] = json.loads(JsonFormatter().format(record))
    return line


def validation_error() -> Exception:
    try:
        LoginRequest.model_validate({"username": "sara", "password": 5, PRIVATE: PRIVATE})
    except ValueError as error:
        return error
    raise AssertionError


def wrapped_error() -> Exception:
    error = RuntimeError("while saving")
    error.__cause__ = validation_error()
    return error


@pytest.mark.parametrize("make", [validation_error, wrapped_error])
def test_log_leaves_out_text_that_quotes_data(make: Callable[[], Exception]) -> None:
    line = log_line(make())

    assert PRIVATE not in json.dumps(line)
    assert "ValidationError" in line["error"]


def test_log_keeps_our_own_text_and_the_line_of_code() -> None:
    line = log_line(RuntimeError("a bug"))

    assert "RuntimeError: a bug" in line["error"]
    assert "test_error_answers.py" in line["error"]


def test_log_line_stays_one_line() -> None:
    """Otherwise text from outside could look like a second, false entry."""
    record = logging.LogRecord("app", logging.INFO, "", 1, "GET %s", ("/a\nERROR fake",), None)

    assert "\n" not in JsonFormatter().format(record)
