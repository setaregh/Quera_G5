"""Loads the test data that the project brief asks for.

    uv run python -m migrations.seed

Names, places and chat text are in Persian, as real users would write them. Everything is saved
in one transaction, so the data is either complete or absent, and loading it twice changes nothing.
"""

import asyncio
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import URL, NullPool, func, select
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.admin_settings import load_admin_settings
from app.core.config import ConfigurationError, Environment
from app.core.passwords import hash_password
from app.db.enums import (
    CaseStatus,
    EventType,
    ItemType,
    MessageStatus,
    RunEndReason,
    RunStatus,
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
    Trip,
    User,
    Vehicle,
)

# For the four test accounts only. The command refuses to run in production.
TEST_PASSWORD = "lost-items-demo"  # noqa: S105

# Any fixed number. Two people loading at the same moment wait for each other.
LOAD_LOCK_ID = 7_305_119

# Iran has used one fixed offset all year since 2022.
TEHRAN = timezone(timedelta(hours=3, minutes=30))


class SeedError(Exception):
    """The test data cannot be loaded here."""


def at(hour: int, minute: int) -> datetime:
    """A time on the evening that the brief describes."""
    return datetime(2026, 12, 20, hour, minute, tzinfo=TEHRAN)


class Chat:
    """Adds messages to one case, in order, the way the application will."""

    def __init__(self, session: AsyncSession, case: Case) -> None:
        self._session = session
        self._case = case

    async def _add(self, **values: object) -> Message:
        self._case.last_message_seq += 1
        message = Message(case_id=self._case.id, seq=self._case.last_message_seq, **values)
        self._session.add(message)
        await self._session.flush()
        return message

    async def person(self, sender: User, text: str) -> Message:
        return await self._add(
            sender_type=SenderType(sender.role),
            sender_id=sender.id,
            client_message_id=uuid.uuid4(),
            content=text,
            status=MessageStatus.COMPLETE,
        )

    async def assistant(self, question: Message, text: str) -> None:
        """The database accepts a finished reply only if it was streaming before."""
        reply = await self._add(
            sender_type=SenderType.ASSISTANT,
            content="",
            status=MessageStatus.STREAMING,
            reply_to_id=question.id,
        )
        reply.content = text
        reply.status = MessageStatus.COMPLETE
        self._session.add(
            ModelRun(
                message_id=reply.id,
                worker_id=uuid.uuid4(),
                status=RunStatus.SUCCEEDED,
                end_reason=RunEndReason.COMPLETED,
                first_token_ms=900,
                total_ms=4000,
                input_tokens=60,
                output_tokens=20,
            )
        )
        await self._session.flush()

    async def event(
        self, event_type: EventType, actor: User, announcement: str | None = None
    ) -> None:
        event = CaseEvent(
            event_type=event_type,
            actor_id=actor.id,
            client_action_id=uuid.uuid4(),
            case_id=self._case.id,
        )
        self._session.add(event)
        await self._session.flush()
        if announcement:
            await self._add(
                sender_type=SenderType.SYSTEM,
                content=announcement,
                status=MessageStatus.COMPLETE,
                event_id=event.id,
            )


async def load(session: AsyncSession) -> bool:
    """Add all test data. Returns False, and changes nothing, if it is already there."""
    await session.execute(select(func.pg_advisory_xact_lock(LOAD_LOCK_ID)))
    if await session.scalar(select(User.id).where(User.username == "passenger1")):
        return False

    password_hash = await asyncio.to_thread(hash_password, TEST_PASSWORD)
    passenger1, passenger2, operator1, operator2 = people = [
        User(username=username, full_name=full_name, role=role, password_hash=password_hash)
        for username, full_name, role in (
            ("passenger1", "نیلوفر کریمی", UserRole.PASSENGER),
            ("passenger2", "رضا احمدی", UserRole.PASSENGER),
            ("operator1", "سارا محمدی", UserRole.OPERATOR),
            ("operator2", "امیر حسینی", UserRole.OPERATOR),
        )
    ]
    shared_car = Vehicle(
        plate="۱۲ب۳۴۵ ایران ۱۱", model="پژو ۴۰۵", color="نقره‌ای", driver_name="حسن رضایی"
    )
    second_car = Vehicle(
        plate="۶۸د۲۱۴ ایران ۲۲", model="سمند", color="سفید", driver_name="علی مرادی"
    )
    third_car = Vehicle(
        plate="۳۵ج۹۷۲ ایران ۴۴", model="پراید", color="مشکی", driver_name="مهدی صادقی"
    )
    session.add_all([*people, shared_car, second_car, third_car])
    await session.flush()

    trips = await add_trips(session, [passenger1, passenger2], [shared_car, second_car, third_car])
    await add_handled_cases(session, trips, passenger1, passenger2, operator1, operator2)
    await add_assistant_chats(session, trips, passenger1, passenger2)
    await add_separate_case(session, trips, passenger1, operator1)
    await add_driver_reports(session, shared_car, second_car, operator1, operator2)
    return True


async def add_trips(
    session: AsyncSession, passengers: list[User], cars: list[Vehicle]
) -> dict[str, Trip]:
    """Two rides that end 27 minutes apart in the same car, and one more each in other cars."""
    passenger1, passenger2 = passengers
    shared_car, second_car, third_car = cars
    trips = {
        "first in shared car": Trip(
            passenger_id=passenger1.id,
            vehicle_id=shared_car.id,
            origin="میدان ونک",
            destination="میدان تجریش",
            started_at=at(18, 55),
            ended_at=at(19, 24),
        ),
        "second in shared car": Trip(
            passenger_id=passenger2.id,
            vehicle_id=shared_car.id,
            origin="میدان تجریش",
            destination="میدان انقلاب",
            started_at=at(19, 28),
            ended_at=at(19, 51),
        ),
        "passenger1 in second car": Trip(
            passenger_id=passenger1.id,
            vehicle_id=second_car.id,
            origin="سعادت‌آباد",
            destination="میدان ونک",
            started_at=at(9, 10),
            ended_at=at(9, 45),
        ),
        "passenger2 in third car": Trip(
            passenger_id=passenger2.id,
            vehicle_id=third_car.id,
            origin="تهران‌پارس",
            destination="میدان فردوسی",
            started_at=at(12, 5),
            ended_at=at(12, 50),
        ),
    }
    session.add_all(trips.values())
    await session.flush()
    return trips


async def add_case(
    session: AsyncSession, code: str, trip: Trip, item_type: ItemType, operator: User | None = None
) -> Case:
    case = Case(
        tracking_code=code,
        trip_id=trip.id,
        item_type=item_type,
        status=CaseStatus.IN_PROGRESS if operator else CaseStatus.ASSISTANT,
        assigned_operator_id=operator.id if operator else None,
        last_message_seq=0,
    )
    session.add(case)
    await session.flush()
    return case


async def add_handled_cases(
    session: AsyncSession,
    trips: dict[str, Trip],
    passenger1: User,
    passenger2: User,
    operator1: User,
    operator2: User,
) -> None:
    """Cases 14 and 15: two passengers of the same car, both missing an earbud case."""
    first = await add_case(
        session, "C-14", trips["first in shared car"], ItemType.EARBUDS, operator1
    )
    chat = Chat(session, first)
    question = await chat.person(
        passenger1, "کیس هندزفری مشکی من با یک بند طوسی، سمت راست صندلی عقب جا مانده است."
    )
    await chat.assistant(question, "آیا نشانه یا برچسب خاصی روی کیس هست؟")
    await chat.person(passenger1, "زیرش یک برچسب کوچک دارد. لطفاً با یک کارشناس صحبت کنم.")
    await chat.event(EventType.OPERATOR_REQUESTED, passenger1)
    await chat.event(EventType.ACCEPTED, operator1, "کارشناس پروندۀ شما را پذیرفت.")
    session.add(
        InternalNote(
            case_id=first.id,
            author_id=operator1.id,
            client_note_id=uuid.uuid4(),
            content="با راننده تماس گرفتم. زیر صندلی جلو را هم می‌گردد.",
        )
    )

    second = await add_case(
        session, "C-15", trips["second in shared car"], ItemType.EARBUDS, operator2
    )
    chat = Chat(session, second)
    question = await chat.person(
        passenger2, "یک کیس هندزفری تیره گم کرده‌ام. روی درپوش آن یک خط افتاده است."
    )
    await chat.assistant(question, "کجای ماشین نشسته بودید؟")
    await chat.person(passenger2, "صندلی عقب، سمت راست.")
    await chat.event(EventType.OPERATOR_REQUESTED, passenger2)
    await chat.event(EventType.ACCEPTED, operator2, "کارشناس پروندۀ شما را پذیرفت.")


async def add_assistant_chats(
    session: AsyncSession, trips: dict[str, Trip], passenger1: User, passenger2: User
) -> None:
    """Four independent chats, for the test with four replies at the same time."""
    chats = (
        ("C-16", "passenger1 in second car", ItemType.BAG, passenger1, "کیف دستی قهوه‌ای‌ام نیست."),
        ("C-17", "passenger2 in third car", ItemType.WALLET, passenger2, "کیف پولم را گم کرده‌ام."),
        (
            "C-18",
            "first in shared car",
            ItemType.GLASSES,
            passenger1,
            "عینک آفتابی‌ام جا مانده است.",
        ),
        (
            "C-19",
            "second in shared car",
            ItemType.KEYS,
            passenger2,
            "دسته‌کلیدم در ماشین افتاده است.",
        ),
    )
    for code, trip, item_type, passenger, text in chats:
        chat = Chat(session, await add_case(session, code, trips[trip], item_type))
        question = await chat.person(passenger, text)
        await chat.assistant(question, "لطفاً رنگ و یک نشانۀ مشخص آن را بنویسید.")


async def add_separate_case(
    session: AsyncSession, trips: dict[str, Trip], passenger: User, operator: User
) -> None:
    """The case an operator opens and adds a note to while the four chats are answered."""
    case = await add_case(
        session, "C-20", trips["passenger1 in second car"], ItemType.CLOTHING, operator
    )
    chat = Chat(session, case)
    await chat.person(passenger, "شال آبی‌ام روی صندلی عقب مانده است.")
    await chat.event(EventType.OPERATOR_REQUESTED, passenger)
    await chat.event(EventType.ACCEPTED, operator, "کارشناس پروندۀ شما را پذیرفت.")


async def add_driver_reports(
    session: AsyncSession,
    shared_car: Vehicle,
    second_car: Vehicle,
    operator1: User,
    operator2: User,
) -> None:
    """F-71 and F-82 are the same object, but nobody has noticed yet. F-93 is another one."""
    reports = (
        ("F-71", shared_car, operator1, "کیس هندزفری مشکی و خالی", at(20, 5), "برچسب مثلثی آبی"),
        ("F-82", shared_car, operator2, "کیس هندزفری مشکی با بند", at(20, 5), "مثلث آبی زیر کیس"),
        ("F-93", second_car, operator1, "کیس هندزفری مشکی", at(10, 30), "خط مورب کنار درگاه شارژ"),
    )
    for code, car, operator, description, found_at, private_mark in reports:
        item = FoundItem()
        session.add(item)
        await session.flush()
        session.add(
            DriverReport(
                tracking_code=code,
                item_id=item.id,
                original_item_id=item.id,
                vehicle_id=car.id,
                created_by_id=operator.id,
                client_report_id=uuid.uuid4(),
                item_type=ItemType.EARBUDS,
                description=description,
                found_place="زیر صندلی جلو",
                found_at=found_at,
                private_mark=private_mark,
            )
        )
    await session.flush()


async def seed(url: URL, environment: Environment) -> bool:
    """Load the data into the given database. Refuses in production."""
    if environment is Environment.PRODUCTION:
        raise SeedError("Test data has a public password, so it is never loaded in production.")
    engine = create_async_engine(url, poolclass=NullPool, hide_parameters=True)
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session, session.begin():
            return await load(session)
    except ProgrammingError as error:
        if "UndefinedTableError" in str(error.orig):
            raise SeedError("There are no tables yet. Run: uv run alembic upgrade head") from None
        raise
    except OSError:
        raise SeedError("The database is not reachable. Run: docker compose up -d --wait") from None
    finally:
        await engine.dispose()


def main() -> None:
    try:
        settings = load_admin_settings()
        loaded = asyncio.run(seed(settings.migrator_url(), settings.app_env))
    except (ConfigurationError, SeedError) as error:
        raise SystemExit(str(error)) from None

    if loaded:
        print("Test data loaded.")
    else:
        print("The test data is already there. Nothing was changed.")
    print(f"Accounts: passenger1, passenger2, operator1, operator2. Password: {TEST_PASSWORD}")


if __name__ == "__main__":
    main()
