"""Authenticated access to passenger case creation."""

from fastapi import APIRouter, Response, status

from app.dependencies import SessionDep
from app.modules.auth.dependencies import CurrentPassenger
from app.modules.cases import service
from app.modules.cases.schemas import CaseResponse, NewCase

router = APIRouter(prefix="/v1/cases", tags=["cases"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_case(
    report: NewCase, passenger: CurrentPassenger, session: SessionDep, response: Response
) -> CaseResponse:
    """Report a lost item from one of the signed-in passenger's trips."""
    response.headers["Cache-Control"] = "no-store"
    case = await service.create_case(session, passenger.id, report)
    return CaseResponse.model_validate(case)
