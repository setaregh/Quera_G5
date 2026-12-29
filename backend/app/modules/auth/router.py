"""Login, logout and the current account."""

from fastapi import APIRouter, Response

from app.dependencies import SessionDep, SettingsDep
from app.modules.auth import service
from app.modules.auth.dependencies import BearerToken, CurrentUser
from app.modules.auth.schemas import LoginRequest, TokenResponse, UserResponse

router = APIRouter(prefix="/v1/auth", tags=["auth"])
_NO_STORE = {"Cache-Control": "no-store", "Pragma": "no-cache"}


@router.post("/login")
async def login(
    body: LoginRequest,
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
) -> TokenResponse:
    response.headers.update(_NO_STORE)
    return await service.login(session, body, settings.jwt_secret)


@router.post("/logout", status_code=204)
async def logout(token: BearerToken, session: SessionDep, settings: SettingsDep) -> Response:
    await service.logout(session, token, settings.jwt_secret)
    return Response(status_code=204, headers=_NO_STORE)


@router.get("/me")
async def me(user: CurrentUser, response: Response) -> UserResponse:
    response.headers.update(_NO_STORE)
    return user
