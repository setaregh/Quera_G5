"""Routes check the shape of a request and call one service function. They hold no other logic."""

from fastapi import APIRouter

from app.dependencies import SessionDep
from app.modules.health import service
from app.modules.health.schemas import HealthResponse

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
async def get_health(session: SessionDep) -> HealthResponse:
    """Answers 503 if the database cannot be used."""
    await service.check_health(session)
    return HealthResponse(status="ok")
