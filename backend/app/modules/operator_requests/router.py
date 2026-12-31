import uuid

from fastapi import APIRouter

from app.dependencies import SessionDep
from app.modules.auth.dependencies import CurrentPassenger
from app.modules.operator_requests import service
from app.modules.operator_requests.schemas import OperatorRequest, OperatorRequestResponse

router = APIRouter(prefix="/v1/cases", tags=["cases"])


@router.post("/{case_id}/operator-request")
async def request_operator(
    case_id: uuid.UUID, request: OperatorRequest, passenger: CurrentPassenger, session: SessionDep
) -> OperatorRequestResponse:
    case = await service.request_operator(session, case_id, passenger.id, request.client_action_id)
    return OperatorRequestResponse.model_validate(case)
