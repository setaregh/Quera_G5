"""Authentication request and response data."""

import uuid

from pydantic import Field, SecretStr

from app.core.schemas import RequestSchema, ResponseSchema
from app.db.enums import UserRole


class LoginRequest(RequestSchema):
    username: str = Field(min_length=1, max_length=150)
    password: SecretStr = Field(min_length=1, max_length=1024)


class TokenResponse(ResponseSchema):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    expires_in: int


class UserResponse(ResponseSchema):
    id: uuid.UUID
    username: str
    full_name: str
    role: UserRole
