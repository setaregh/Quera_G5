"""Bearer authentication and role dependencies for protected routes."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.errors import ForbiddenError
from app.db.enums import UserRole
from app.dependencies import SessionDep, SettingsDep
from app.modules.auth import service
from app.modules.auth.schemas import UserResponse
from app.modules.auth.tokens import SessionClaims, invalid_session, verify_token

_bearer = HTTPBearer(auto_error=False)


def bearer_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> str:
    if credentials is None or len(credentials.credentials) > 4096:
        raise invalid_session()
    return credentials.credentials


BearerToken = Annotated[str, Depends(bearer_token)]


def verified_claims(token: BearerToken, settings: SettingsDep) -> SessionClaims:
    """Share the verified token identity across dependencies on this request."""
    return verify_token(token, settings.jwt_secret)


VerifiedClaims = Annotated[SessionClaims, Depends(verified_claims)]


async def current_user(claims: VerifiedClaims, session: SessionDep) -> UserResponse:
    return await service.authenticate(session, claims)


CurrentUser = Annotated[UserResponse, Depends(current_user)]


def current_operator(user: CurrentUser) -> UserResponse:
    if user.role is not UserRole.OPERATOR:
        raise ForbiddenError("operator_required", "An operator account is required.")
    return user


CurrentOperator = Annotated[UserResponse, Depends(current_operator)]


def current_passenger(user: CurrentUser) -> UserResponse:
    if user.role is not UserRole.PASSENGER:
        raise ForbiddenError("passenger_required", "A passenger account is required.")
    return user


CurrentPassenger = Annotated[UserResponse, Depends(current_passenger)]
