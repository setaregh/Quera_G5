"""Summaries in the support panel. Every route needs an operator."""

import uuid

from fastapi import APIRouter, Depends, Response

from app.dependencies import BackgroundDep, DatabaseDep, SessionDep, SummaryModelDep
from app.modules.auth.dependencies import CurrentOperator
from app.modules.summaries import service
from app.modules.summaries.prompt import SummaryText
from app.modules.summaries.schemas import ApproveSummary, SummaryResponse
from app.modules.summaries.worker import write_summary


def _never_cache(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(
    prefix="/v1/support/cases/{case_id}", tags=["support"], dependencies=[Depends(_never_cache)]
)


@router.get("/summary")
async def get_summary(
    case_id: uuid.UUID, operator: CurrentOperator, session: SessionDep
) -> SummaryResponse | None:
    """The newest summary of the chat, or null if nobody has asked for one."""
    summary = await service.get_newest(session, case_id)
    return None if summary is None else SummaryResponse.model_validate(summary)


@router.post("/summaries")
async def request_summary(
    case_id: uuid.UUID,
    operator: CurrentOperator,
    session: SessionDep,
    database: DatabaseDep,
    background: BackgroundDep,
    model: SummaryModelDep,
) -> SummaryResponse:
    """Start a summary. It is ready when its status is no longer ``generating``."""
    summary, job = await service.request_summary(session, case_id)
    if job is not None:
        background.start(write_summary(database, model, job), f"summary {job.summary_id}")
    return SummaryResponse.model_validate(summary)


@router.post("/summaries/{summary_id}/approve")
async def approve_summary(
    case_id: uuid.UUID,
    summary_id: uuid.UUID,
    text: ApproveSummary,
    operator: CurrentOperator,
    session: SessionDep,
) -> SummaryResponse:
    parts = SummaryText(text.item_details, text.open_points, text.next_question)
    return SummaryResponse.model_validate(
        await service.approve(session, case_id, summary_id, operator.id, parts)
    )


@router.post("/summaries/{summary_id}/reject")
async def reject_summary(
    case_id: uuid.UUID, summary_id: uuid.UUID, operator: CurrentOperator, session: SessionDep
) -> SummaryResponse:
    return SummaryResponse.model_validate(
        await service.reject(session, case_id, summary_id, operator.id)
    )
