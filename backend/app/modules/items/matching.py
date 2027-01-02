import re
import uuid
from collections.abc import Sequence
from datetime import timedelta

from sqlalchemy import ColumnElement, and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.db.enums import CaseStatus, ItemType, SenderType
from app.models import Case, DriverReport, Message, Trip
from app.modules.items.schemas import (
    MatchReason,
    MatchResponse,
    PassengerMessageResponse,
    PersonResponse,
    ReportVehicleResponse,
)

MAX_CANDIDATES = 200
MAX_MATCHES = 20
SAME_DAY = timedelta(hours=24)

_JOINER = "\u200c"
_IGNORED_MARKS = "\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0654"
_LETTERS = str.maketrans("كيى", "کیی", _IGNORED_MARKS)
_WORD = re.compile(rf"[^\W\d_]+(?:{_JOINER}[^\W\d_]+)*")
_COMMON_WORDS = frozenset(
    _WORD.findall(
        "از در با به و که را هم یک یه من ما است هست بود شد شده روی رو زیر توی تو این آن اون "
        "جا مانده مونده جامانده گم کردم کردیم پیدا دارد داره داشت فکر کنم باشد ولی اما برای "
        "ماشین خودرو صندلی وسیله کنار داخل کوچک بزرگ کمی خیلی لطفا ممنون سلام"
    )
)


async def find_matches(
    session: AsyncSession, reports: Sequence[DriverReport], reserved_case_id: uuid.UUID | None
) -> list[MatchResponse]:
    types = {report.item_type for report in reports}
    query = (
        select(Case)
        .join(Case.trip)
        .where(Case.status != CaseStatus.CLOSED, or_(*(_same_ride(report) for report in reports)))
        .options(
            joinedload(Case.assigned_operator),
            joinedload(Case.trip).options(joinedload(Trip.passenger), joinedload(Trip.vehicle)),
        )
        .order_by(Case.item_type.in_(types).desc(), Trip.ended_at.desc(), Case.created_at.desc())
        .limit(MAX_CANDIDATES)
    )
    if reserved_case_id is not None:
        query = query.where(Case.id != reserved_case_id)
    cases = (await session.scalars(query)).all()
    if not cases:
        return []
    ids = [case.id for case in cases]
    first = await _passenger_messages(session, ids, newest=False)
    last = await _passenger_messages(session, ids, newest=True)
    matches = [
        _describe(case, reports, first[case.id], last[case.id])
        for case in cases
        if case.id in first
    ]
    matches.sort(key=lambda match: _closeness(match, reports), reverse=True)
    return matches[:MAX_MATCHES]


def words(text: str) -> dict[str, str]:
    found = _WORD.findall(text.translate(_LETTERS).lower())
    spelled = {word.replace(_JOINER, ""): word for word in found}
    return {key: word for key, word in spelled.items() if len(key) > 1 and key not in _COMMON_WORDS}


def _same_ride(report: DriverReport) -> ColumnElement[bool]:
    return and_(Trip.vehicle_id == report.vehicle_id, Trip.started_at <= report.found_at)


async def _passenger_messages(
    session: AsyncSession, case_ids: Sequence[uuid.UUID], *, newest: bool
) -> dict[uuid.UUID, Message]:
    messages = await session.scalars(
        select(Message)
        .where(Message.case_id.in_(case_ids), Message.sender_type == SenderType.PASSENGER)
        .distinct(Message.case_id)
        .order_by(Message.case_id, Message.seq.desc() if newest else Message.seq)
    )
    return {message.case_id: message for message in messages}


def _describe(
    case: Case, reports: Sequence[DriverReport], first: Message, last: Message
) -> MatchResponse:
    trip = case.trip
    found = words(" ".join(report.description for report in reports))
    told = words(f"{first.content} {last.content}")
    shared = sorted(word for key, word in found.items() if key in told)
    reasons = [MatchReason.SAME_VEHICLE]
    if any(report.item_type == case.item_type for report in reports):
        reasons.append(MatchReason.SAME_TYPE)
    if any(report.found_at - trip.ended_at <= SAME_DAY for report in reports):
        reasons.append(MatchReason.SAME_DAY)
    if shared:
        reasons.append(MatchReason.SHARED_WORDS)
    operator = case.assigned_operator
    return MatchResponse(
        id=case.id,
        tracking_code=case.tracking_code,
        item_type=ItemType(case.item_type),
        status=case.status,
        assigned_operator=PersonResponse.model_validate(operator) if operator else None,
        passenger=PersonResponse.model_validate(trip.passenger),
        vehicle=ReportVehicleResponse.model_validate(trip.vehicle),
        trip_ended_at=trip.ended_at,
        description=first.content,
        last_message=PassengerMessageResponse.model_validate(last),
        reasons=reasons,
        shared_words=shared,
    )


def _closeness(match: MatchResponse, reports: Sequence[DriverReport]) -> tuple[bool, int, float]:
    gap = min(abs((report.found_at - match.trip_ended_at).total_seconds()) for report in reports)
    return MatchReason.SAME_TYPE in match.reasons, len(match.shared_words), -gap
