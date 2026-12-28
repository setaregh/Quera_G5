"""Every error has one shape, and neither the answer nor the log repeats personal data."""

from __future__ import annotations

import json
import logging
import traceback
from collections.abc import AsyncIterator, Callable, Iterator
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from sqlalchemy.orm.exc import StaleDataError

from app.core import errors
from app.core.background import BackgroundWork
from app.core.config import Environment, load_web_settings
from app.core.logging import JsonFormatter, configure_logging
from app.core.schemas import RequestSchema
from app.db.engine import create_database
from app.dependencies import Resources, provide
from app.main import create_app
from tests.web import browser

PRIVATE = "my phone number is 0912"


class LoginRequest(RequestSchema):
    username: str
    password: str


@pytest.fixture
def app(required_settings: None) -> FastAPI:
    """The real application without its database, plus one route for each kind of failure."""
    app = create_app(load_web_settings(env_file=None))

    def failing_route(path: str, error: Exception) -> None:
        async def route() -> None:
            raise error

        app.get(path)(route)

    failing_route("/bug", RuntimeError("a bug"))
    failing_route("/stale", StaleDataError())
    failing_route("/pool", PoolTimeoutError())
    failing_route("/own-timeout", TimeoutError())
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
    async with browser(app) as client:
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
        ("/own-timeout", 500, "internal_error"),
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


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "no-such-host.invalid"])
async def test_health_answers_503_without_a_database(
    monkeypatch: pytest.MonkeyPatch, required_settings: None, host: str
) -> None:
    monkeypatch.setenv("DB_HOST", host)
    monkeypatch.setenv("DB_PORT", "1")
    settings = load_web_settings(env_file=None)
    app, database = create_app(settings), create_database(settings)
    provide(app, Resources(settings, database, BackgroundWork()))

    async with browser(app) as client:
        answer = await client.get("/api/health")
    await database.close()

    assert (answer.status_code, answer.json()["error"]["code"]) == (503, "database_unavailable")
    assert host not in answer.text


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

    assert PRIVATE not in "".join(traceback.format_exception(caught.value))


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


def test_log_leaves_out_the_text_of_unknown_libraries() -> None:
    """For example of an AI client, whose errors quote the prompt."""

    class ClientError(Exception):
        pass

    line = log_line(ClientError(PRIVATE))

    assert PRIVATE not in json.dumps(line)
    assert "ClientError" in line["error"]
    assert "test_error_answers.py" in line["error"]


def test_log_keeps_the_text_of_our_own_errors() -> None:
    line = log_line(errors.ConflictError("case_closed", "The case is already closed."))

    assert "ConflictError: The case is already closed." in line["error"]


def test_log_shows_every_error_of_a_group() -> None:
    line = log_line(ExceptionGroup("two tasks", [KeyError("one"), ZeroDivisionError()]))

    assert "KeyError" in line["error"]
    assert "ZeroDivisionError" in line["error"]


def test_log_survives_an_error_taken_out_of_its_group() -> None:
    """The group is then the context of an error that it contains."""
    try:
        raise ExceptionGroup("tasks", [KeyError(PRIVATE)])
    except ExceptionGroup as group:
        try:
            raise group.exceptions[0]
        except KeyError as error:
            line = log_line(error)

    assert line["error"].count("KeyError") >= 1
    assert "ExceptionGroup" in line["error"]
    assert PRIVATE not in line["error"]


@pytest.fixture
def restored_loggers() -> Iterator[None]:
    ours, access = logging.getLogger("app"), logging.getLogger("uvicorn.access")
    before = ours.handlers, ours.level, access.disabled
    yield
    ours.handlers, ours.level, access.disabled = before


@pytest.mark.usefixtures("restored_loggers")
def test_production_log_is_set_up_to_protect_data(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(Environment.PRODUCTION)

    try:
        raise ValueError(PRIVATE)
    except ValueError:
        logging.getLogger("app.test").exception("Failed")

    (line,) = capsys.readouterr().out.splitlines()
    assert json.loads(line)["message"] == "Failed"
    assert PRIVATE not in line
    assert logging.getLogger("uvicorn.access").disabled, "it would write query strings"


async def test_log_line_of_a_request_has_its_duration(
    client: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="app")
    await client.get("/no-such-address")

    line = json.loads(JsonFormatter().format(caplog.records[-1]))
    assert line["message"] == "GET /no-such-address 404"
    assert line["duration_ms"] >= 0


def test_log_line_stays_one_line() -> None:
    """Otherwise text from outside could look like a second, false entry."""
    record = logging.LogRecord("app", logging.INFO, "", 1, "GET %s", ("/a\nERROR fake",), None)

    assert "\n" not in JsonFormatter().format(record)
