"""Every fixed list of values stored in the database.

Changing a list also needs a migration that replaces the matching check constraint.
"""

from enum import StrEnum


class UserRole(StrEnum):
    PASSENGER = "passenger"
    OPERATOR = "operator"


class CaseStatus(StrEnum):
    ASSISTANT = "assistant"
    WAITING = "waiting"
    IN_PROGRESS = "in_progress"
    CLOSED = "closed"


class CloseOutcome(StrEnum):
    DELIVERED = "delivered"
    NOT_DELIVERED = "not_delivered"


class EventType(StrEnum):
    OPERATOR_REQUESTED = "operator_requested"
    ACCEPTED = "accepted"
    HANDED_OFF = "handed_off"
    RESERVED = "reserved"
    RESERVATION_CANCELLED = "reservation_cancelled"
    DELIVERED = "delivered"
    CLOSED = "closed"
    ITEMS_MERGED = "items_merged"


RESERVATION_EVENTS = (EventType.RESERVED, EventType.RESERVATION_CANCELLED, EventType.DELIVERED)


class SenderType(StrEnum):
    PASSENGER = "passenger"
    OPERATOR = "operator"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class MessageStatus(StrEnum):
    STREAMING = "streaming"
    COMPLETE = "complete"
    INTERRUPTED = "interrupted"
    FAILED = "failed"


class SummaryStatus(StrEnum):
    GENERATING = "generating"
    DRAFT = "draft"
    APPROVED = "approved"
    REJECTED = "rejected"
    FAILED = "failed"


class RunStatus(StrEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    ABANDONED = "abandoned"


class RunEndReason(StrEnum):
    COMPLETED = "completed"
    PROVIDER_ERROR = "provider_error"
    PROVIDER_TIMEOUT = "provider_timeout"
    PASSENGER_STOPPED = "passenger_stopped"
    OPERATOR_TOOK_OVER = "operator_took_over"
    REPLACED_BY_RETRY = "replaced_by_retry"
    SHUTDOWN = "shutdown"
    LEASE_EXPIRED = "lease_expired"


class ReservationStatus(StrEnum):
    ACTIVE = "active"
    CANCELLED = "cancelled"
    DELIVERED = "delivered"
