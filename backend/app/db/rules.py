"""What the API answers when the database refuses a write or cannot be used.

Services check first and raise a clear error. These answers cover what a check cannot: two requests
at the same moment, a request that is repeated, or a database that is busy or away.
"""

import asyncpg
from sqlalchemy.exc import DBAPIError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from sqlalchemy.orm.exc import StaleDataError

from app.core.errors import AppError, ConflictError, UnavailableError
from app.db.connection import DatabaseUnavailableError
from app.db.driver import driver_error

_ITEM_CHANGED = ("item_changed", "The item was reserved or merged in the meantime. Load it again.")
_DUPLICATE = ("duplicate_request", "This request was already carried out.")
_RESERVATION_ENDED = ("reservation_ended", "The reservation was already cancelled or delivered.")
_RUN_LOST = ("run_ownership_lost", "Another process ended this AI call.")

RUN_LOST_RULES = ("tr_model_runs_expired_lease_is_lost", "tr_model_runs_ended_is_final")

# Rules that correct code can run into, because of something that happened at the same moment. Any
# other rule can only be broken by a bug, and becomes a 500.
CONFLICTS: dict[str, tuple[str, str]] = {
    "uq_reservations_one_live_per_item": (
        "item_already_reserved",
        "The item is already reserved or delivered.",
    ),
    "fk_reservations_live_item_unmerged": _ITEM_CHANGED,
    "fk_found_items_target_unmerged": _ITEM_CHANGED,
    "fk_driver_reports_item_unmerged": _ITEM_CHANGED,
    "tr_reservations_ended_is_final": _RESERVATION_ENDED,
    "uq_case_events_once_per_reservation": _RESERVATION_ENDED,
    "uq_messages_client_id": _DUPLICATE,
    "uq_internal_notes_client_id": _DUPLICATE,
    "uq_driver_reports_client_id": _DUPLICATE,
    "uq_case_events_action": _DUPLICATE,
    "uq_messages_one_live_reply": ("reply_in_progress", "This question already has a reply."),
    "tr_messages_final_is_immutable": ("message_is_final", "A saved message cannot change."),
    **dict.fromkeys(RUN_LOST_RULES, _RUN_LOST),
    "uq_users_username": ("username_taken", "This username is already in use."),
    "uq_vehicles_plate": ("vehicle_exists", "A vehicle with this plate already exists."),
}

_BUSY = (
    asyncpg.DeadlockDetectedError,
    asyncpg.IdleInTransactionSessionTimeoutError,
    asyncpg.LockNotAvailableError,
    asyncpg.QueryCanceledError,
    asyncpg.SerializationError,
    asyncpg.TransactionTimeoutError,
)
DATABASE_ERRORS = (DBAPIError, DatabaseUnavailableError, PoolTimeoutError, StaleDataError)


def broken_rule(error: BaseException) -> str | None:
    """The name of the database rule that refused a write, if that is what happened.

    Use it when a service expects a rule to answer, such as a repeated message::

        except IntegrityError as error:
            if broken_rule(error) != "uq_messages_client_id":
                raise
    """
    name = getattr(driver_error(error), "constraint_name", None)
    return name if isinstance(name, str) else None


def translate(error: Exception) -> AppError | None:
    """The answer for one of ``DATABASE_ERRORS``, or None if it is a bug on our side."""
    if isinstance(error, StaleDataError):
        return ConflictError("outdated_version", "It changed in the meantime. Load it again.")
    if (conflict := CONFLICTS.get(broken_rule(error) or "")) is not None:
        return ConflictError(*conflict)

    if isinstance(error, PoolTimeoutError) or isinstance(driver_error(error), _BUSY):
        return UnavailableError("busy", "Too much is happening at once. Try again.")
    connection_lost = isinstance(error, DBAPIError) and error.connection_invalidated
    if isinstance(error, DatabaseUnavailableError) or connection_lost:
        return UnavailableError("database_unavailable", "The database is not available. Try again.")
    return None
