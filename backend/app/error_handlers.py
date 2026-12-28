"""Turns every error into the same kind of answer: a status, a stable code and a request ID."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.core.errors import AppError, UnavailableError
from app.core.logging import describe
from app.core.request_context import error_response
from app.db.driver import driver_error
from app.db.rules import DATABASE_ERRORS, broken_rule, translate

logger = logging.getLogger(__name__)


async def _app_error(_request: Request, error: AppError) -> JSONResponse:
    logger.info("Refused: %s", error.code)
    return error_response(error.status_code, error.code, error.message, headers=error.headers)


async def _database_error(request: Request, error: Exception) -> JSONResponse:
    if (answer := translate(error)) is None:
        raise error  # a bug on our side, answered with 500 by RequestContextMiddleware
    level = logging.ERROR if isinstance(answer, UnavailableError) else logging.WARNING
    logger.log(level, "Database: %s", broken_rule(error) or describe(driver_error(error) or error))
    return await _app_error(request, answer)


async def _invalid_request(_request: Request, error: RequestValidationError) -> JSONResponse:
    # The values stay out of the answer. A wrong login request would otherwise repeat a password.
    fields = [
        {"field": ".".join(str(part) for part in problem["loc"]), "message": problem["msg"]}
        for problem in error.errors()
    ]
    return error_response(422, "invalid_request", "Some fields are not valid.", fields=fields)


async def _http_error(_request: Request, error: HTTPException) -> JSONResponse:
    """Unknown addresses and wrong methods, which the framework reports itself."""
    codes = {404: "not_found", 405: "method_not_allowed"}
    code = codes.get(error.status_code, "http_error")
    return error_response(error.status_code, code, str(error.detail), headers=error.headers)


def add_error_handlers(app: FastAPI) -> None:
    handlers = {
        AppError: _app_error,
        RequestValidationError: _invalid_request,
        HTTPException: _http_error,
        **dict.fromkeys(DATABASE_ERRORS, _database_error),
    }
    for error_class, handler in handlers.items():
        app.add_exception_handler(error_class, handler)  # type: ignore[arg-type]
