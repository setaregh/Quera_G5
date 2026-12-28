"""What the health route answers."""

from typing import Literal

from app.core.schemas import ResponseSchema


class HealthResponse(ResponseSchema):
    status: Literal["ok"]
