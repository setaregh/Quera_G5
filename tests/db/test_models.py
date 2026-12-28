"""The models work through the web role, in async code."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest
from sqlalchemy import inspect, select
from sqlalchemy.exc import InvalidRequestError, StatementError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import RelationshipDirection, selectinload
from sqlalchemy.orm.exc import StaleDataError

from app import models
from app.db.engine import Database
from app.db.enums import (
    CaseStatus,
    EventType,
    MessageStatus,
    ReservationStatus,
    SenderType,
    UserRole,
)
from app.models import (
    Case,
    CaseEvent,
    DriverReport,
    FoundItem,
    InternalNote,
    Message,
    ModelRun,
    Reservation,
    Summary,
    Trip,
    User,
    Vehicle,
)

if TYPE_CHECKING:
    from tests.db.connections import EngineFor

pytestmark = pytest.mark.usefixtures("tables")

NOW = datetime(2026, 1, 5, 20, 0, tzinfo=UTC)
ALL_RELATIONSHIPS = [
    pytest.param(name, relationship.key, id=f"{name}.{relationship.key}")
    for name in models.__all__
    for relationship in inspect(getattr(models, name)).relationships
]


@pytest.fixture
def web_session(database: Database) -> async_sessionmaker[AsyncSession]:
    return database.request_sessions


@pytest.fixture
async def case(engine_for: EngineFor, web_session: async_sessionmaker[AsyncSession]) -> Case:
    """A case in progress. Only the table owner may add its passenger, operator and trip."""
    passenger = User(username="p", password_hash="x", full_name="P", role=UserRole.PASSENGER)  # noqa: S106
    operator = User(username="o", password_hash="x", full_name="O", role=UserRole.OPERATOR)  # noqa: S106
    trip = Trip(
        passenger=passenger,
        vehicle=Vehicle(plate="12A345", model="Pride", color="white", driver_name="D"),
        origin="Vanak",
        destination="Tajrish",
        started_at=NOW - timedelta(hours=1),
        ended_at=NOW,
    )
    async with AsyncSession(engine_for("app_migrator"), expire_on_commit=False) as owner:
        owner.add_all([trip, operator])
        await owner.commit()

    async with web_session.begin() as session:
        new_case = Case(
            trip_id=trip.id,
            item_type="earbuds",
            status=CaseStatus.IN_PROGRESS,
            assigned_operator_id=operator.id,
        )
        session.add(new_case)
    return new_case


@pytest.fixture
async def everything(case: Case, web_session: async_sessionmaker[AsyncSession]) -> None:
    """At least one row in every table, added by the web role."""
    async with web_session.begin() as session:
        trip = await session.get_one(Trip, case.trip_id)
        operator_id = case.assigned_operator_id
        item = FoundItem()
        session.add(item)
        await session.flush()
        reservation = Reservation(
            item_id=item.id, case_id=case.id, reserve_reason="match", reserved_by_id=operator_id
        )
        report = DriverReport(
            item_id=item.id,
            original_item_id=item.id,
            vehicle_id=trip.vehicle_id,
            created_by_id=operator_id,
            client_report_id=uuid.uuid4(),
            item_type="earbuds",
            description="black case",
            found_place="under the seat",
            found_at=NOW,
            private_mark="blue triangle",
        )
        question = Message(
            case_id=case.id,
            seq=1,
            sender_type=SenderType.PASSENGER,
            sender_id=trip.passenger_id,
            client_message_id=uuid.uuid4(),
            content="My earbuds are gone",
            status=MessageStatus.COMPLETE,
        )
        session.add_all([reservation, report, question])
        await session.flush()
        event = CaseEvent(
            event_type=EventType.RESERVED,
            actor_id=operator_id,
            client_action_id=uuid.uuid4(),
            case_id=case.id,
            reservation_id=reservation.id,
            reason="match",
        )
        answer = Message(
            case_id=case.id,
            seq=2,
            sender_type=SenderType.ASSISTANT,
            content="",
            status=MessageStatus.STREAMING,
            reply_to_id=question.id,
        )
        note = InternalNote(
            case_id=case.id, author_id=operator_id, client_note_id=uuid.uuid4(), content="called"
        )
        summary = Summary(case_id=case.id, last_message_id=question.id)
        session.add_all([event, answer, note, summary])
        await session.flush()
        lease = datetime.now(UTC) + timedelta(seconds=15)
        session.add(ModelRun(message_id=answer.id, worker_id=uuid.uuid4(), lease_expires_at=lease))


@pytest.mark.usefixtures("everything")
@pytest.mark.parametrize(("model_name", "relationship"), ALL_RELATIONSHIPS)
async def test_every_relationship_loads_only_when_asked_for(
    web_session: async_sessionmaker[AsyncSession], model_name: str, relationship: str
) -> None:
    """Async code cannot load it on first use, so forgetting to must be a clear error."""
    model = getattr(models, model_name)

    async with web_session.begin() as session:
        forgotten = (await session.scalars(select(model).limit(1))).one()
        with pytest.raises(InvalidRequestError, match="lazy='raise'"):
            getattr(forgotten, relationship)

    async with web_session.begin() as session:
        query = select(model).options(selectinload(getattr(model, relationship)))
        for row in (await session.scalars(query)).all():
            getattr(row, relationship)


@pytest.mark.usefixtures("everything")
async def test_related_rows_are_the_right_ones(
    web_session: async_sessionmaker[AsyncSession], case: Case
) -> None:
    options = [
        selectinload(Case.messages).selectinload(Message.reply_to),
        selectinload(Case.reservations).selectinload(Reservation.item),
        selectinload(Case.events).selectinload(CaseEvent.reservation),
    ]
    async with web_session.begin() as session:
        loaded = await session.get_one(Case, case.id, options=options)

    question, answer = loaded.messages
    assert (question.seq, answer.seq) == (1, 2)
    assert answer.reply_to is question
    assert question.reply_to is None
    (reservation,), (event,) = loaded.reservations, loaded.events
    assert event.reservation is reservation
    assert reservation.status is ReservationStatus.ACTIVE
    assert reservation.item.is_merged is False


async def test_database_fills_in_generated_values(case: Case) -> None:
    assert case.id.version == 7
    assert case.tracking_code.startswith("C-")
    assert case.version == 1
    assert case.created_at.tzinfo is not None


async def test_change_raises_version_and_reads_values_back(
    web_session: async_sessionmaker[AsyncSession], case: Case
) -> None:
    async with web_session.begin() as session:
        loaded = await session.get_one(Case, case.id)
        loaded.last_message_seq += 1
        await session.flush()

        # Neither line needs another query, which async code could not run here.
        assert loaded.version == 2
        assert loaded.updated_at > case.updated_at


async def test_outdated_copy_cannot_overwrite_a_newer_one(
    web_session: async_sessionmaker[AsyncSession], case: Case
) -> None:
    async with web_session.begin() as session:
        old_copy = await session.get_one(Case, case.id)
    async with web_session.begin() as session:
        (await session.get_one(Case, case.id)).item_type = "phone"

    async def save_the_old_copy() -> None:
        async with web_session.begin() as session:
            session.add(old_copy)
            old_copy.item_type = "wallet"

    with pytest.raises(StaleDataError):
        await save_the_old_copy()


def test_relationships_follow_the_column_with_their_name() -> None:
    """A copied line could otherwise show the wrong person or item."""
    for name, key in (parameter.values for parameter in ALL_RELATIONSHIPS):
        relationship = inspect(getattr(models, str(name))).relationships[str(key)]
        if relationship.direction is RelationshipDirection.MANYTOONE:
            assert [column.name for column in relationship.local_columns] == [f"{key}_id"]


@pytest.mark.usefixtures("everything")
async def test_protected_columns_are_never_loaded(
    web_session: async_sessionmaker[AsyncSession],
) -> None:
    async with web_session.begin() as session:
        user = (await session.scalars(select(User).limit(1))).one()
        report = (await session.scalars(select(DriverReport))).one()

        with pytest.raises(InvalidRequestError, match="password_hash"):
            _ = user.password_hash
        with pytest.raises(InvalidRequestError, match="private_mark"):
            _ = report.private_mark


async def test_unknown_status_is_refused_before_it_reaches_the_database(
    web_session: async_sessionmaker[AsyncSession], case: Case
) -> None:
    async with web_session.begin() as session:
        with pytest.raises(StatementError, match="'finished' is not a valid CaseStatus"):
            await session.scalars(select(Case).where(Case.status == "finished"))
