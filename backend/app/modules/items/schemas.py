"""Data accepted from and returned to operators."""

import uuid
from datetime import UTC, datetime
from typing import Annotated

from pydantic import AwareDatetime, Field, StringConstraints, field_validator

from app.core.schemas import RequestSchema, ResponseSchema
from app.db.enums import ItemType

# PostgreSQL translate removes characters beyond the end of the replacement string.
_SEPARATORS = " \t\n\r\v\f\u00a0\u200c\u200e\u200f\u202f\u2013\u2014-/\\.|،:"
PLATE_SOURCE = "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩كيى" + _SEPARATORS
PLATE_TARGET = "01234567890123456789کیی"
_PLATE_MAP = str.maketrans(
    PLATE_SOURCE[: len(PLATE_TARGET)], PLATE_TARGET, PLATE_SOURCE[len(PLATE_TARGET) :]
)


def normalize_plate(value: str) -> str:
    plate = value.translate(_PLATE_MAP)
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


class RegisterReport(RequestSchema):
    client_report_id: uuid.UUID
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
            return value.astimezone(UTC)
        except OverflowError:
            raise ValueError("Timestamp outside the supported range.") from None


class RegistrationReceipt(ResponseSchema):
    id: uuid.UUID
    tracking_code: str
    original_item_id: uuid.UUID
    client_report_id: uuid.UUID
    created_at: datetime
