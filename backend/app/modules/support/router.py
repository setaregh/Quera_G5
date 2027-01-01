import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.db.enums import ItemType
from app.dependencies import SessionDep
from app.modules.auth.dependencies import CurrentOperator
from app.modules.support import service
from app.modules.support.schemas import (
    WITHOUT_NUL,
    AcceptCase,
    CaseDetailResponse,
    CaseList,
    CaseSummaryResponse,
    ChatMessageResponse,
    CloseCase,
    HandOffCase,
    NewNote,
    NewReply,
    NoteResponse,
    PersonResponse,
)


def _never_cache(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/v1/support", tags=["support"], dependencies=[Depends(_never_cache)])


@router.get("/operators")
async def list_operators(operator: CurrentOperator, session: SessionDep) -> list[PersonResponse]:
    operators = await service.list_operators(session)
    return [PersonResponse.model_validate(person) for person in operators]


@router.get("/cases")
async def list_cases(
    operator: CurrentOperator,
    session: SessionDep,
    response: Response,
    case_list: Annotated[CaseList | None, Query(alias="list")] = None,
    tracking_code: Annotated[
        str | None, Query(min_length=1, max_length=20, pattern=WITHOUT_NUL)
    ] = None,
    item_type: ItemType | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
) -> list[CaseSummaryResponse]:
    cases, total = await service.list_cases(
        session,
        operator.id,
        case_list=case_list,
        tracking_code=tracking_code,
        item_type=item_type,
        limit=limit,
        offset=offset,
    )
    response.headers["X-Total-Count"] = str(total)
    return [CaseSummaryResponse.model_validate(case) for case in cases]


@router.get("/cases/{case_id}")
async def get_case(
    case_id: uuid.UUID, operator: CurrentOperator, session: SessionDep
) -> CaseDetailResponse:
    return CaseDetailResponse.model_validate(await service.get_case(session, case_id))


@router.post("/cases/{case_id}/accept")
async def accept_case(
    case_id: uuid.UUID, action: AcceptCase, operator: CurrentOperator, session: SessionDep
) -> CaseDetailResponse:
    case = await service.accept_case(session, case_id, operator.id, action)
    return CaseDetailResponse.model_validate(case)


@router.post("/cases/{case_id}/hand-off")
async def hand_off_case(
    case_id: uuid.UUID, action: HandOffCase, operator: CurrentOperator, session: SessionDep
) -> CaseDetailResponse:
    case = await service.hand_off_case(session, case_id, operator.id, action)
    return CaseDetailResponse.model_validate(case)


@router.post("/cases/{case_id}/close")
async def close_case(
    case_id: uuid.UUID, action: CloseCase, operator: CurrentOperator, session: SessionDep
) -> CaseDetailResponse:
    case = await service.close_case(session, case_id, operator.id, action)
    return CaseDetailResponse.model_validate(case)


@router.post("/cases/{case_id}/notes")
async def add_note(
    case_id: uuid.UUID, note: NewNote, operator: CurrentOperator, session: SessionDep
) -> NoteResponse:
    return NoteResponse.model_validate(await service.add_note(session, case_id, operator.id, note))


@router.post("/cases/{case_id}/replies")
async def send_reply(
    case_id: uuid.UUID, reply: NewReply, operator: CurrentOperator, session: SessionDep
) -> ChatMessageResponse:
    message = await service.send_reply(session, case_id, operator.id, reply)
    return ChatMessageResponse.model_validate(message)
