"""What the API answers when the database refuses a write.

Services check first and raise a clear error. These answers cover what a check cannot: two requests
at the same moment, or a request that is repeated.
"""

import asyncpg
from sqlalchemy.exc import DBAPIError

from app.core.errors import AppError, ConflictError, UnavailableError

_ITEM_CHANGED = ("item_changed", "The item was reserved or merged in the meantime. Load it again.")
_DUPLICATE = ("duplicate_request", "This request was already carried out.")
_RESERVATION_ENDED = ("reservation_ended", "The reservation was already cancelled or delivered.")
_RUN_LOST = ("run_ownership_lost", "Another process ended this AI call.")

# Rules that correct code can run into. Each has a code and a message for the API.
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
    "tr_model_runs_expired_lease_is_lost": _RUN_LOST,
    "tr_model_runs_ended_is_final": _RUN_LOST,
    "uq_users_username": ("username_taken", "This username is already in use."),
    "uq_vehicles_plate": ("vehicle_exists", "A vehicle with this plate already exists."),
}

# Rules that only wrong code can break. They become a 500 and an error in the log.
BUGS = frozenset(
    {
        "ck_case_events_case",
        "ck_case_events_handoff",
        "ck_case_events_items",
        "ck_case_events_reason",
        "ck_case_events_reservation",
        "ck_case_events_type",
        "ck_cases_close_reason",
        "ck_cases_closed",
        "ck_cases_operator",
        "ck_cases_outcome",
        "ck_cases_status",
        "ck_found_items_merge_complete",
        "ck_found_items_not_self",
        "ck_messages_event",
        "ck_messages_human",
        "ck_messages_reply",
        "ck_messages_sender_type",
        "ck_messages_status",
        "ck_model_runs_counts",
        "ck_model_runs_end_reason",
        "ck_model_runs_lease",
        "ck_model_runs_one_parent",
        "ck_model_runs_status",
        "ck_reservations_cancel_reason",
        "ck_reservations_ended",
        "ck_reservations_status",
        "ck_summaries_review",
        "ck_summaries_status",
        "ck_summaries_text",
        "ck_trips_time_order",
        "ck_users_role",
        "fk_case_events_reservation_same_case",
        "fk_messages_event_same_case",
        "fk_messages_reply_same_case",
        "fk_summaries_message_same_case",
        "tr_messages_reply_starts_streaming",
        "tr_messages_text_only_grows",
        "tr_model_runs_live_lease_is_kept",
        "uq_cases_tracking_code",
        "uq_driver_reports_tracking_code",
        "uq_messages_case_seq",
        "uq_messages_event",
        "uq_model_runs_fencing_token",
        "uq_model_runs_message",
        "uq_model_runs_summary",
    }
)

# PostgreSQL error codes for problems that pass
_BUSY = {
    "40001",  # serialization failure
    "40P01",  # deadlock
    "55P03",  # waited too long for a lock
    "57014",  # statement took too long
    "25P03",  # transaction was idle for too long
    "25P04",  # transaction took too long
}
_UNREACHABLE = {
    "53300",  # too many connections
    "57P01",  # server is shutting down
    "57P02",
    "57P03",  # server is starting
}


def broken_rule(error: BaseException) -> str | None:
    """The name of the database rule that refused a write, if that is what happened.

    Use it when a service expects a rule to answer, such as a repeated message::

        except IntegrityError as error:
            if broken_rule(error) != "uq_messages_client_id":
                raise
    """
    if not isinstance(error, DBAPIError):
        return None
    name = getattr(getattr(error.orig, "__cause__", None), "constraint_name", None)
    return name if isinstance(name, str) else None


def sqlstate_of(error: DBAPIError | asyncpg.PostgresError) -> str | None:
    """PostgreSQL's five-character error code."""
    source = error.orig if isinstance(error, DBAPIError) else error
    sqlstate = getattr(source, "sqlstate", None)
    return sqlstate if isinstance(sqlstate, str) else None


def translate(error: DBAPIError | asyncpg.PostgresError) -> AppError | None:
    """The answer for a database error, or None if it is a bug on our side.

    An error while opening a connection comes straight from the driver. All others are wrapped.
    """
    if (conflict := CONFLICTS.get(broken_rule(error) or "")) is not None:
        return ConflictError(*conflict)
    sqlstate = sqlstate_of(error)
    if sqlstate in _BUSY:
        return UnavailableError("busy", "Too much is happening at once. Try again.")
    lost = isinstance(error, DBAPIError) and error.connection_invalidated
    if lost or sqlstate in _UNREACHABLE:
        return UnavailableError("database_unavailable", "The database is not available. Try again.")
    return None
