"""Errors that services raise when a request cannot be carried out.

``code`` is part of the API, and the frontend chooses its text by it, so do not change one that is
in use. ``message`` is for developers. Never put personal data in either.
"""

from collections.abc import Mapping
from typing import ClassVar


class AppError(Exception):
    """Base class. Raise one of the classes below."""

    status_code = 500
    headers: ClassVar[Mapping[str, str]] = {}

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class UnauthorizedError(AppError):
    """Nobody is logged in, or the login is no longer valid."""

    status_code = 401
    headers: ClassVar[Mapping[str, str]] = {"WWW-Authenticate": "Bearer"}


class ForbiddenError(AppError):
    """This user may see the thing but may not do this to it."""

    status_code = 403


class NotFoundError(AppError):
    """It does not exist, or this user may not know that it does."""

    status_code = 404


class ConflictError(AppError):
    """Something changed in the meantime, or the request was already carried out."""

    status_code = 409


class UnavailableError(AppError):
    """A temporary problem. The same request may work in a moment."""

    status_code = 503
    headers: ClassVar[Mapping[str, str]] = {"Retry-After": "1"}
