"""Asks for a summary of a chat, and lets an operator correct and approve it, or reject it."""

import uuid
from dataclasses import dataclass, replace
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.errors import ConflictError, NotFoundError
from app.db.enums import CaseStatus, RunEndReason, RunStatus, SenderType, SummaryStatus
from app.db.leases import RunOwner, end_run, start_run
from app.db.locks import lock_case, lock_model_run
from app.models import Case, Message, ModelRun, Summary, User
from app.modules.chat.model import ModelMessage
from app.modules.summaries.limits import check_summary_limit
from app.modules.summaries.prompt import SummaryText, build_prompt


@dataclass(frozen=True)
class SummaryJob:
    """A summary that is saved and still empty. The worker needs this to write it."""

    case_id: uuid.UUID
    summary_id: uuid.UUID
    owner: RunOwner
    prompt: list[ModelMessage]


@dataclass(frozen=True)
class SummaryView:
    """A summary, and whether the passenger has written since."""

    id: uuid.UUID
    status: SummaryStatus
    is_outdated: bool
    item_details: str | None
    open_points: str | None
    next_question: str | None
    last_message_id: uuid.UUID
    reviewed_by: User | None
    reviewed_at: datetime | None
    created_at: datetime
    last_approved: "SummaryView | None" = None


async def get_newest(session: AsyncSession, case_id: uuid.UUID) -> SummaryView | None:
    async with session.begin():
        if await session.get(Case, case_id) is None:
            raise NotFoundError("case_not_found", f"There is no such case: {case_id}")
        summary = await _newest(session, case_id)
        return None if summary is None else await _view(session, summary)


async def request_summary(
    session: AsyncSession, case_id: uuid.UUID
) -> tuple[SummaryView, SummaryJob | None]:
    """Start a new summary. If one of the same messages is being written, return that one."""
    async with session.begin():
        case = await lock_case(session, case_id)
        _require_open(case)
        last_message_id = await _last_passenger_message(session, case.id)
        if last_message_id is None:
            raise ConflictError("nothing_to_summarize", "The passenger has not written anything.")
        newest = await _newest(session, case.id)
        writing = newest if newest and newest.status is SummaryStatus.GENERATING else None
        if writing is not None and writing.last_message_id == last_message_id:
            return await _view(session, writing), None
        await check_summary_limit(session, case.id)
        if writing is not None:
            await _end_run_of(session, writing)

        chat = await session.scalars(
            select(Message).where(Message.case_id == case.id).order_by(Message.seq)
        )
        prompt = build_prompt(chat.all())
        summary = Summary(
            case_id=case.id, last_message_id=last_message_id, status=SummaryStatus.GENERATING
        )
        session.add(summary)
        await session.flush()
        owner = await start_run(session, summary_id=summary.id)
        job = SummaryJob(case.id, summary.id, owner, prompt)
        return await _view(session, await _load(session, case.id, summary.id)), job


async def approve(
    session: AsyncSession,
    case_id: uuid.UUID,
    summary_id: uuid.UUID,
    operator_id: uuid.UUID,
    text: SummaryText,
) -> SummaryView:
    """Save the operator's text. Repeating the same request changes nothing."""
    async with session.begin():
        case = await lock_case(session, case_id)
        summary = await _load(session, case.id, summary_id)
        if summary.status is SummaryStatus.APPROVED and _text_of(summary) == text:
            return await _view(session, summary)
        _require_open(case)
        _require_draft(summary)
        # The case is locked, so the passenger cannot write between this check and the approval.
        if summary.last_message_id != await _last_passenger_message(session, case.id):
            raise ConflictError("summary_outdated", "The passenger has written something new.")
        summary.item_details, summary.open_points, summary.next_question = text
        return await _review(session, summary, SummaryStatus.APPROVED, operator_id)


async def reject(
    session: AsyncSession, case_id: uuid.UUID, summary_id: uuid.UUID, operator_id: uuid.UUID
) -> SummaryView:
    async with session.begin():
        case = await lock_case(session, case_id)
        summary = await _load(session, case.id, summary_id)
        if summary.status is SummaryStatus.REJECTED:
            return await _view(session, summary)
        _require_open(case)
        _require_draft(summary)
        return await _review(session, summary, SummaryStatus.REJECTED, operator_id)


async def _review(
    session: AsyncSession, summary: Summary, status: SummaryStatus, operator_id: uuid.UUID
) -> SummaryView:
    summary.status = status
    summary.reviewed_by_id = operator_id
    summary.reviewed_at = func.clock_timestamp()
    await session.flush()
    return await _view(session, await _load(session, summary.case_id, summary.id))


async def _newest(
    session: AsyncSession, case_id: uuid.UUID, status: SummaryStatus | None = None
) -> Summary | None:
    query = (
        select(Summary)
        .where(Summary.case_id == case_id)
        .options(joinedload(Summary.reviewed_by))
        .order_by(Summary.created_at.desc(), Summary.id.desc())
        .limit(1)
    )
    if status is not None:
        query = query.where(Summary.status == status)
    summary: Summary | None = await session.scalar(query)
    return summary


async def _load(session: AsyncSession, case_id: uuid.UUID, summary_id: uuid.UUID) -> Summary:
    summary = await session.scalar(
        select(Summary)
        .where(Summary.id == summary_id, Summary.case_id == case_id)
        .options(joinedload(Summary.reviewed_by))
        .execution_options(populate_existing=True)
    )
    if summary is None:
        raise NotFoundError("summary_not_found", "There is no such summary in this case.")
    return summary


async def _last_passenger_message(session: AsyncSession, case_id: uuid.UUID) -> uuid.UUID | None:
    message_id: uuid.UUID | None = await session.scalar(
        select(Message.id)
        .where(Message.case_id == case_id, Message.sender_type == SenderType.PASSENGER)
        .order_by(Message.seq.desc())
        .limit(1)
    )
    return message_id


async def _end_run_of(session: AsyncSession, summary: Summary) -> None:
    run_id = await session.scalar(
        select(ModelRun.id).where(
            ModelRun.summary_id == summary.id, ModelRun.status == RunStatus.RUNNING
        )
    )
    if run_id is not None:
        run = await lock_model_run(session, run_id)
        await end_run(session, run, RunEndReason.REPLACED_BY_RETRY)
        await session.flush()


async def _view(session: AsyncSession, summary: Summary) -> SummaryView:
    newest_message_id = await _last_passenger_message(session, summary.case_id)
    view = _as_view(summary, newest_message_id)
    if summary.status is SummaryStatus.APPROVED:
        return view
    approved = await _newest(session, summary.case_id, SummaryStatus.APPROVED)
    if approved is None:
        return view
    return replace(view, last_approved=_as_view(approved, newest_message_id))


def _as_view(summary: Summary, newest_message_id: uuid.UUID | None) -> SummaryView:
    return SummaryView(
        id=summary.id,
        status=summary.status,
        is_outdated=summary.last_message_id != newest_message_id,
        item_details=summary.item_details,
        open_points=summary.open_points,
        next_question=summary.next_question,
        last_message_id=summary.last_message_id,
        reviewed_by=summary.reviewed_by,
        reviewed_at=summary.reviewed_at,
        created_at=summary.created_at,
    )


def _text_of(summary: Summary) -> tuple[str | None, str | None, str | None]:
    return summary.item_details, summary.open_points, summary.next_question


def _require_open(case: Case) -> None:
    if case.status is CaseStatus.CLOSED:
        raise ConflictError("case_closed", "The case is already closed.")


def _require_draft(summary: Summary) -> None:
    if summary.status is not SummaryStatus.DRAFT:
        raise ConflictError("summary_not_a_draft", "Only a draft can be approved or rejected.")
