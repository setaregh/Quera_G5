"""Issue and verify short-lived, session-bound JWTs."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from pydantic import SecretStr

from app.core.errors import UnauthorizedError
from app.db.enums import UserRole

ACCESS_LIFETIME = timedelta(minutes=30)
ISSUER = "lost-items"
AUDIENCE = "lost-items-api"


@dataclass(frozen=True)
class SessionClaims:
    user_id: uuid.UUID
    session_id: uuid.UUID
    role: UserRole


def issue_token(
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    role: UserRole,
    expires_at: datetime,
    secret: SecretStr,
) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user_id),
            "sid": str(session_id),
            "role": role.value,
            "iat": int(now.timestamp()),
            "exp": int(expires_at.timestamp()),
            "iss": ISSUER,
            "aud": AUDIENCE,
        },
        secret.get_secret_value(),
        algorithm="HS256",
    )


def invalid_session() -> UnauthorizedError:
    return UnauthorizedError("invalid_session", "A valid login is required.")


def verify_token(token: str, secret: SecretStr) -> SessionClaims:
    try:
        claims = jwt.decode(
            token,
            secret.get_secret_value(),
            algorithms=["HS256"],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={"require": ["sub", "sid", "role", "iat", "exp", "iss", "aud"]},
        )
        return SessionClaims(
            uuid.UUID(claims["sub"]), uuid.UUID(claims["sid"]), UserRole(claims["role"])
        )
    except (jwt.InvalidTokenError, ValueError, TypeError, KeyError, AttributeError):
        raise invalid_session() from None
