"""Data accepted from and returned to operators."""

import uuid
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Annotated

from pydantic import AwareDatetime, Field, StringConstraints, field_validator

from app.core.schemas import RequestSchema, ResponseSchema
from app.db.enums import CaseStatus, ItemType, ReservationStatus

# PostgreSQL translate removes characters beyond the end of the replacement string.
_SEPARATORS = " \t\n\r\v\f\u00a0\u200c\u200e\u200f\u202f\u2013\u2014-/\\.|،:"
PLATE_SOURCE = "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩كيى" + _SEPARATORS
PLATE_TARGET = "01234567890123456789کیی"
_PLATE_MAP = str.maketrans(
    PLATE_SOURCE[: len(PLATE_TARGET)], PLATE_TARGET, PLATE_SOURCE[len(PLATE_TARGET) :]
)


CLOCK_DIFFERENCE = timedelta(minutes=5)


def normalize_text(value: str) -> str:
    return value.translate(_PLATE_MAP)


def normalize_plate(value: str) -> str:
    plate = normalize_text(value)
    if sum(char.isalnum() for char in plate) < 3 or "\x00" in plate:
        raise ValueError("Enter at least three letters or digits.")
    return plate


class VehicleResponse(ResponseSchema):
    id: uuid.UUID
    plate: str
    model: str
    color: str


class VehicleResults(ResponseSchema):
    vehicles: list[VehicleResponse]


RequiredText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ReportFields(RequestSchema):
    vehicle_id: uuid.UUID
    item_type: ItemType
    description: RequiredText
    found_place: RequiredText
    found_at: AwareDatetime
    private_mark: str | None = Field(default=None, repr=False)

    @field_validator("description", "found_place", "private_mark")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if "\x00" in value:
            raise ValueError("Invalid text.")
        return value.strip() or None

    @field_validator("found_at", mode="before")
    @classmethod
    def timestamp_string(cls, value: object) -> object:
        if not isinstance(value, (str, datetime)) or (
            isinstance(value, str) and "T" not in value.upper()
        ):
            raise ValueError("Use an ISO timestamp with a time zone.")
        return value

    @field_validator("found_at")
    @classmethod
    def utc_time(cls, value: datetime) -> datetime:
        try:
            value = value.astimezone(UTC)
        except OverflowError:
            raise ValueError("Timestamp outside the supported range.") from None
        if value > datetime.now(UTC) + CLOCK_DIFFERENCE:
            raise ValueError("An item cannot be found in the future.")
        return value


class RegisterReport(ReportFields):
    client_report_id: uuid.UUID


class EditReport(ReportFields):
    item_version: int = Field(ge=1, description="The version of the item on the screen.")


class MergeItems(RequestSchema):
    client_action_id: uuid.UUID
    other_item_id: uuid.UUID


class RegistrationReceipt(ResponseSchema):
    id: uuid.UUID
    tracking_code: str
    original_item_id: uuid.UUID
    client_report_id: uuid.UUID
    created_at: datetime


class ItemStatus(StrEnum):
    FREE = "free"
    RESERVED = "reserved"
    DELIVERED = "delivered"


class MatchReason(StrEnum):
    SAME_VEHICLE = "same_vehicle"
    SAME_TYPE = "same_type"
    SAME_DAY = "same_day"
    SHARED_WORDS = "shared_words"


class PersonResponse(ResponseSchema):
    id: uuid.UUID
    full_name: str


class ReportVehicleResponse(VehicleResponse):
    driver_name: str


class ReportResponse(ResponseSchema):
    id: uuid.UUID
    tracking_code: str
    vehicle: ReportVehicleResponse
    item_type: ItemType
    description: str
    found_place: str
    found_at: datetime
    created_by: PersonResponse
    created_at: datetime


class MarkedReportResponse(ReportResponse):
    private_mark: str | None


class ReservedCaseResponse(ResponseSchema):
    id: uuid.UUID
    tracking_code: str
    assigned_operator: PersonResponse | None


class ItemReservationResponse(ResponseSchema):
    id: uuid.UUID
    status: ReservationStatus
    case: ReservedCaseResponse
    reserve_reason: str
    reserved_by: PersonResponse
    reserved_at: datetime
    cancel_reason: str | None
    ended_by: PersonResponse | None
    ended_at: datetime | None


class ItemSummaryResponse(ResponseSchema):
    id: uuid.UUID
    version: int
    status: ItemStatus
    reports: list[ReportResponse]
    reservation: ItemReservationResponse | None


class PassengerMessageResponse(ResponseSchema):
    id: uuid.UUID
    content: str
    created_at: datetime


class MatchResponse(ResponseSchema):
    id: uuid.UUID
    tracking_code: str
    item_type: ItemType
    status: CaseStatus
    assigned_operator: PersonResponse | None
    passenger: PersonResponse
    vehicle: ReportVehicleResponse
    trip_ended_at: datetime
    description: str
    last_message: PassengerMessageResponse
    reasons: list[MatchReason]
    shared_words: list[str]


class ItemDetailResponse(ResponseSchema):
    id: uuid.UUID
    version: int
    status: ItemStatus
    reports: list[MarkedReportResponse]
    reservation: ItemReservationResponse | None
    past_reservations: list[ItemReservationResponse]
    matches: list[MatchResponse]
