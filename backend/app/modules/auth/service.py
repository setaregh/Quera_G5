"""Authentication and revocation. Each database operation uses a short transaction."""

import hmac
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime

from pydantic import SecretStr
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import UnauthorizedError
from app.core.passwords import verify_password
from app.models import LoginSession, User
from app.modules.auth.limits import LoginLimiter
from app.modules.auth.schemas import LoginRequest, TokenResponse, UserResponse
from app.modules.auth.tokens import (
    ACCESS_LIFETIME,
    SessionClaims,
    invalid_session,
    issue_token,
    verify_token,
)

# A valid, unused Argon2id hash keeps unknown accounts on the password verification path.
_DUMMY_HASH = (
    "$argon2id$v=19$m=65536,t=3,p=4$dRujUGoZXoivsQbBaIQGCw"
    "$ZAEdXY7qpU2jjYh8wLP1dudOPCW9zB9Ixw0CQvSsnkY"
)


@dataclass(frozen=True)
class Credentials:
    user_id: uuid.UUID
    password_hash: str = field(repr=False)
    is_active: bool


async def _credentials(session: AsyncSession, username: str) -> Credentials | None:
    credentials = func.get_login_credentials(username).table_valued(
        "user_id", "password_hash", "is_active"
    )
    async with session.begin():
        result = await session.execute(
            select(credentials.c.user_id, credentials.c.password_hash, credentials.c.is_active)
        )
        row = result.one_or_none()
        return Credentials(row.user_id, row.password_hash, row.is_active) if row else None


async def login(
    session: AsyncSession,
    request: LoginRequest,
    secret: SecretStr,
    limiter: LoginLimiter,
    client: str,
) -> TokenResponse:
    limiter.check(client)
    credentials = await _credentials(session, request.username)
    valid = await verify_password(
        request.password.get_secret_value(),
        credentials.password_hash if credentials else _DUMMY_HASH,
    )
    if not valid or credentials is None or not credentials.is_active:
        raise UnauthorizedError("invalid_credentials", "Invalid username or password.")

    # Password verification runs outside a transaction. Recheck for password changes or
    # deactivation before creating the session.
    current = await _credentials(session, request.username)
    if (
        current is None
        or not current.is_active
        or current.user_id != credentials.user_id
        or not hmac.compare_digest(current.password_hash, credentials.password_hash)
    ):
        raise UnauthorizedError("invalid_credentials", "Invalid username or password.")

    expires_at = datetime.now(UTC).replace(microsecond=0) + ACCESS_LIFETIME
    async with session.begin():
        role = await session.scalar(
            select(User.role).where(User.id == current.user_id, User.is_active.is_(True))
        )
        if role is None:
            raise UnauthorizedError("invalid_credentials", "Invalid username or password.")
        login_session = LoginSession(user_id=current.user_id, expires_at=expires_at)
        session.add(login_session)
        await session.flush()
        token = issue_token(current.user_id, login_session.id, role, expires_at, secret)

    return TokenResponse(access_token=token, expires_in=int(ACCESS_LIFETIME.total_seconds()))


async def authenticate(session: AsyncSession, claims: SessionClaims) -> UserResponse:
    async with session.begin():
        return await require_session(session, claims)


async def require_session(
    session: AsyncSession, claims: SessionClaims, *, lock_session: bool = False
) -> UserResponse:
    """Check the live account and token's session inside the caller's transaction."""
    query = (
        select(User)
        .join(LoginSession, LoginSession.user_id == User.id)
        .where(
            User.id == claims.user_id,
            User.role == claims.role,
            User.is_active.is_(True),
            LoginSession.id == claims.session_id,
            LoginSession.revoked_at.is_(None),
            LoginSession.expires_at > func.clock_timestamp(),
        )
    )
    if lock_session:
        # The web role can lock login_sessions but has no UPDATE rights on users.
        query = query.with_for_update(read=True, of=LoginSession)
    user = await session.scalar(query)
    if user is None:
        raise invalid_session()
    return UserResponse.model_validate(user)


async def logout(session: AsyncSession, token: str, secret: SecretStr) -> None:
    """Revoke this session only. Repeating logout with the same valid token is safe."""
    claims = verify_token(token, secret)
    async with session.begin():
        await session.execute(
            update(LoginSession)
            .where(
                LoginSession.id == claims.session_id,
                LoginSession.user_id == claims.user_id,
                LoginSession.revoked_at.is_(None),
            )
            .values(revoked_at=func.now())
        )
