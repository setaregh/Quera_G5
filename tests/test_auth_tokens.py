"""JWT validation and bounded login throttling, without a database."""

import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from pydantic import SecretStr

from app.core.errors import UnauthorizedError
from app.modules.auth.limits import LoginLimiter, RateLimitedError
from app.modules.auth.tokens import ACCESS_LIFETIME, AUDIENCE, ISSUER, issue_token, verify_token

SECRET = SecretStr("test-signing-key-" * 5)


def test_token_round_trip() -> None:
    user_id, session_id = uuid.uuid4(), uuid.uuid4()
    token = issue_token(user_id, session_id, datetime.now(UTC) + ACCESS_LIFETIME, SECRET)

    claims = verify_token(token, SECRET)
    assert (claims.user_id, claims.session_id) == (user_id, session_id)


@pytest.mark.parametrize(
    "problem", ["expired", "issuer", "audience", "missing", "subject", "algorithm"]
)
def test_invalid_tokens_are_rejected(problem: str) -> None:
    now = datetime.now(UTC)
    payload: dict[str, object] = {
        "sub": str(uuid.uuid4()),
        "sid": str(uuid.uuid4()),
        "iat": int((now - timedelta(minutes=2)).timestamp()),
        "exp": int((now + timedelta(minutes=2)).timestamp()),
        "iss": ISSUER,
        "aud": AUDIENCE,
    }
    algorithm = "HS256"
    if problem == "expired":
        payload["exp"] = int((now - timedelta(minutes=1)).timestamp())
    elif problem == "issuer":
        payload["iss"] = "other"
    elif problem == "audience":
        payload["aud"] = "other"
    elif problem == "missing":
        del payload["sid"]
    elif problem == "subject":
        payload["sub"] = "not-a-uuid"
    elif problem == "algorithm":
        algorithm = "HS384"
    token = jwt.encode(payload, SECRET.get_secret_value(), algorithm=algorithm)

    with pytest.raises(UnauthorizedError) as error:
        verify_token(token, SECRET)
    assert error.value.code == "invalid_session"


def test_token_signed_with_another_key_is_rejected() -> None:
    token = issue_token(uuid.uuid4(), uuid.uuid4(), datetime.now(UTC) + ACCESS_LIFETIME, SECRET)
    with pytest.raises(UnauthorizedError):
        verify_token(token, SecretStr("another-test-signing-key-" * 3))


def test_login_limit_expires_and_is_per_client() -> None:
    now = [0.0]
    limiter = LoginLimiter(lambda: now[0])
    for _ in range(10):
        limiter.check("first")
    with pytest.raises(RateLimitedError):
        limiter.check("first")
    limiter.check("second")

    now[0] = 60.0
    limiter.check("first")


def test_login_limit_bounds_client_storage(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.modules.auth import limits

    monkeypatch.setattr(limits, "MAX_CLIENTS", 2)
    now = [0.0]
    limiter = LoginLimiter(lambda: now[0])
    limiter.check("first")
    limiter.check("second")
    with pytest.raises(RateLimitedError):
        limiter.check("third")
    now[0] = 60.0
    limiter.check("third")
