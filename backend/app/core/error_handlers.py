"""Turns every error into the same kind of answer: a status, a stable code and a request ID."""

import logging

import asyncpg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from sqlalchemy.orm.exc import StaleDataError
from starlette.exceptions import HTTPException

from app.core.errors import AppError
from app.core.request_context import error_response
from app.db.rules import broken_rule, sqlstate_of, translate

logger = logging.getLogger(__name__)


async def _app_error(_request: Request, error: AppError) -> JSONResponse:
    logger.info("Refused: %s", error.code)
    return error_response(error.status_code, error.code, error.message)


async def _database_error(
    request: Request, error: DBAPIError | asyncpg.PostgresError
) -> JSONResponse:
    if (answer := translate(error)) is None:
        raise error  # a bug on our side, answered with 500 by RequestContextMiddleware
    logger.warning("Database refused: %s", broken_rule(error) or sqlstate_of(error))
    return await _app_error(request, answer)


async def _outdated_copy(_request: Request, _error: StaleDataError) -> JSONResponse:
    return error_response(409, "outdated_version", "It changed in the meantime. Load it again.")


async def _no_free_connection(_request: Request, _error: PoolTimeoutError) -> JSONResponse:
    logger.warning("Every database connection is in use")
    return error_response(503, "busy", "Too much is happening at once. Try again.")


async def _no_database(_request: Request, _error: OSError) -> JSONResponse:
    logger.error("The database is not reachable")
    return error_response(503, "database_unavailable", "The database is not available. Try again.")


async def _invalid_request(_request: Request, error: RequestValidationError) -> JSONResponse:
    # The values stay out of the answer. A wrong login request would otherwise repeat a password.
    fields = [
        {"field": ".".join(str(part) for part in problem["loc"]), "message": problem["msg"]}
        for problem in error.errors()
    ]
    return error_response(422, "invalid_request", "Some fields are not valid.", {"fields": fields})


async def _http_error(_request: Request, error: HTTPException) -> JSONResponse:
    """Unknown addresses and wrong methods, which the framework reports itself."""
    codes = {404: "not_found", 405: "method_not_allowed"}
    answer = error_response(
        error.status_code, codes.get(error.status_code, "http_error"), str(error.detail)
    )
    answer.headers.update(error.headers or {})
    return answer


def add_error_handlers(app: FastAPI) -> None:
    handlers = {
        AppError: _app_error,
        DBAPIError: _database_error,
        asyncpg.PostgresError: _database_error,
        StaleDataError: _outdated_copy,
        PoolTimeoutError: _no_free_connection,
        ConnectionError: _no_database,
        TimeoutError: _no_database,
        RequestValidationError: _invalid_request,
        HTTPException: _http_error,
    }
    for error_class, handler in handlers.items():
        app.add_exception_handler(error_class, handler)  # type: ignore[arg-type]
