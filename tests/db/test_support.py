from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator, Coroutine
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING

import httpx
import pytest

from app.core.background import BackgroundWork
from app.core.config import WebSettings
from app.core.errors import ConflictError
from app.core.passwords import hash_password
from app.db.engine import Database
from app.db.leases import OwnershipLostError, RunOwner, owned_run, start_run
from app.dependencies import Resources, provide
from app.main import create_app
from app.models import Message
from app.modules.support import service
from scripts.check_integrity import find_problems
from tests.db.records import FOUND_AT, Records
from tests.web import browser

if TYPE_CHECKING:
    from tests.db.connections import Connect, Connection, EngineFor

SIGN_IN_TEXT = "test credential for the support panel"
PASSENGER_SECRETS = ("Called the driver", "notes", "events", "assigned_operator")


@dataclass
class Person:
    id: uuid.UUID
    client: httpx.AsyncClient
    token: str

    async def get(self, path: str, **query: str) -> httpx.Response:
        return await self.client.get(f"/api/v1{path}", params=query, headers=self._headers)

    async def post(self, path: str, **body: object) -> httpx.Response:
        values = {name: str(value) for name, value in body.items()}
        return await self.client.post(f"/api/v1{path}", json=values, headers=self._headers)

    @property
    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}


@dataclass
class People:
    sara: Person
    amir: Person
    passenger: Person
    stranger: Person


@pytest.fixture
async def client(
    tables: None, database: Database, web_settings: WebSettings
) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(web_settings)
    provide(app, Resources(web_settings, database, BackgroundWork()))
    async with browser(app) as client:
        yield client


@pytest.fixture
async def people(client: httpx.AsyncClient, records: Records) -> People:
    hashed = await hash_password(SIGN_IN_TEXT)

    async def person(name: str, role: str) -> Person:
        user_id = await records.user(role, username=name, full_name=name, password_hash=hashed)
        answer = await client.post(
            "/api/v1/auth/login", json={"username": name, "password": SIGN_IN_TEXT}
        )
        return Person(user_id, client, answer.json()["access_token"])

    return People(
        sara=await person("sara", "operator"),
        amir=await person("amir", "operator"),
        passenger=await person("passenger", "passenger"),
        stranger=await person("stranger", "passenger"),
    )


@pytest.fixture
async def waiting(people: People, records: Records) -> uuid.UUID:
    trip = await records.trip(passenger_id=people.passenger.id)
    return await records.case(trip_id=trip, status="waiting")


@pytest.fixture
async def saras(people: People, records: Records) -> uuid.UUID:
    trip = await records.trip(passenger_id=people.passenger.id)
    return await records.case(trip_id=trip, assigned_operator_id=people.sara.id)


def code(answer: httpx.Response) -> str:
    return str(answer.json()["error"]["code"])


def ids(answer: httpx.Response) -> list[str]:
    assert answer.status_code == 200, answer.text
    return [case["id"] for case in answer.json()]


async def count(records: Records, table: str, case_id: uuid.UUID) -> int:
    total: int = await records.web.fetchval(
        f"SELECT count(*) FROM {table} WHERE case_id = $1", case_id
    )
    return total


async def at_once(
    holder: Connection, case_id: uuid.UUID, *requests: Coroutine[object, object, httpx.Response]
) -> list[httpx.Response]:
    transaction = holder.transaction()
    await transaction.start()
    await holder.execute("SELECT id FROM cases WHERE id = $1 FOR UPDATE", case_id)
    sent = [asyncio.create_task(request) for request in requests]
    try:
        for _ in range(500):
            blocked = await holder.fetchval("SELECT count(*) FROM pg_locks WHERE NOT granted")
            if blocked >= len(sent):
                break
            await asyncio.sleep(0.01)
        else:
            pytest.fail("The requests never overlapped, so this test proves nothing.")
    finally:
        await transaction.commit()
    return list(await asyncio.gather(*sent))


async def start_reply(
    database: Database, records: Records, case_id: uuid.UUID
) -> tuple[uuid.UUID, RunOwner]:
    reply = await records.reply(case_id, content="What colour")
    async with database.background_sessions() as session, session.begin():
        return reply, await start_run(session, message_id=reply)


async def test_passenger_can_neither_read_nor_change_anything(
    people: People, waiting: uuid.UUID, records: Records
) -> None:
    note = {"case_id": waiting, "author_id": people.sara.id, "client_note_id": uuid.uuid4()}
    await records.insert("internal_notes", {**note, "content": "Called the driver"})
    before = await records.web.fetchrow("SELECT * FROM cases WHERE id = $1", waiting)

    for person in (people.passenger, people.stranger):
        case = f"/support/cases/{waiting}"
        answers = [
            await person.get("/support/operators"),
            await person.get("/support/cases"),
            await person.get(case),
            await person.post(f"{case}/accept", client_action_id=uuid.uuid4()),
            await person.post(
                f"{case}/hand-off", client_action_id=uuid.uuid4(), to_operator_id=people.sara.id
            ),
            await person.post(f"{case}/close", client_action_id=uuid.uuid4(), reason="x"),
            await person.post(f"{case}/notes", client_note_id=uuid.uuid4(), content="x"),
            await person.post(f"{case}/replies", client_message_id=uuid.uuid4(), content="x"),
        ]
        assert [answer.status_code for answer in answers] == [403] * len(answers)
        assert {code(answer) for answer in answers} == {"operator_required"}
        for answer in answers:
            assert not any(secret in answer.text for secret in PASSENGER_SECRETS)

    assert await records.web.fetchrow("SELECT * FROM cases WHERE id = $1", waiting) == before
    assert await count(records, "internal_notes", waiting) == 1
    assert await count(records, "case_events", waiting) == 0
    assert await count(records, "messages", waiting) == 0


async def test_panel_needs_a_login(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/v1/support/cases")).status_code == 401


async def test_unknown_case_is_not_found(people: People) -> None:
    case = f"/support/cases/{uuid.uuid4()}"
    answers = [
        await people.sara.get(case),
        await people.sara.post(f"{case}/accept", client_action_id=uuid.uuid4()),
        await people.sara.post(f"{case}/notes", client_note_id=uuid.uuid4(), content="x"),
    ]
    assert [(answer.status_code, code(answer)) for answer in answers] == [
        (404, "case_not_found")
    ] * 3


async def test_each_list_shows_its_own_cases(
    people: People, waiting: uuid.UUID, saras: uuid.UUID, records: Records
) -> None:
    amirs = await records.case(assigned_operator_id=people.amir.id)
    with_assistant = await records.case(status="assistant")
    closed = await records.case(
        status="closed", closed_at=FOUND_AT, close_outcome="not_delivered", close_reason="Lost"
    )

    for operator, mine in ((people.sara, saras), (people.amir, amirs)):
        assert ids(await operator.get("/support/cases", list="waiting")) == [str(waiting)]
        assert ids(await operator.get("/support/cases", list="mine")) == [str(mine)]
        assert ids(await operator.get("/support/cases", list="closed")) == [str(closed)]
    everything = ids(await people.sara.get("/support/cases"))
    assert set(everything) == {str(row) for row in (waiting, saras, amirs, with_assistant, closed)}


async def test_lists_are_sorted_and_come_in_pages(people: People, records: Records) -> None:
    waiting, closed = [], []
    for days in range(3):
        moment = FOUND_AT + timedelta(days=days)
        waiting.append(str(await records.case(status="waiting", created_at=moment)))
        closed.append(
            str(await records.case(status="closed", closed_at=moment, close_outcome="delivered"))
        )

    assert ids(await people.sara.get("/support/cases", list="waiting")) == waiting
    assert ids(await people.sara.get("/support/cases", list="closed")) == closed[::-1]
    page = await people.sara.get("/support/cases", list="waiting", limit="1", offset="1")
    assert ids(page) == [waiting[1]]
    assert page.headers["x-total-count"] == "3"
    for query, total in (
        ({"list": "closed"}, "3"),
        ({"list": "mine"}, "0"),
        ({}, "6"),
        ({"list": "waiting", "item_type": "bag"}, "0"),
    ):
        answer = await people.sara.get("/support/cases", limit="1", **query)
        assert answer.headers["x-total-count"] == total


@pytest.mark.parametrize("typed", ["C-14", "c-14", "14", " 14 ", "۱۴"])
async def test_search_finds_a_tracking_code(people: People, records: Records, typed: str) -> None:
    wanted = await records.case(tracking_code="C-14")
    await records.case(tracking_code="C-140")

    assert ids(await people.sara.get("/support/cases", tracking_code=typed)) == [str(wanted)]


@pytest.mark.parametrize("typed", ["C-999", "F-71", "%", "' OR 1=1 --"])
async def test_search_without_a_match_is_empty(
    people: People, waiting: uuid.UUID, typed: str
) -> None:
    assert ids(await people.sara.get("/support/cases", tracking_code=typed)) == []


async def test_filter_by_item_type_works_inside_a_list(
    people: People, waiting: uuid.UUID, records: Records
) -> None:
    bag = await records.case(status="waiting", item_type="bag")
    await records.case(item_type="bag", assigned_operator_id=people.sara.id)

    answer = await people.sara.get("/support/cases", list="waiting", item_type="bag")
    assert ids(answer) == [str(bag)]


@pytest.mark.parametrize(
    "query",
    [
        {"list": "other"},
        {"item_type": "spaceship"},
        {"limit": "101"},
        {"offset": "-1"},
        {"tracking_code": "\x00"},
    ],
)
async def test_wrong_filter_is_refused(people: People, query: dict[str, str]) -> None:
    answer = await people.sara.get("/support/cases", **query)
    assert (answer.status_code, code(answer)) == (422, "invalid_request")


async def test_case_page_shows_everything_an_operator_needs(
    people: People, saras: uuid.UUID, records: Records
) -> None:
    await records.message(saras, sender_id=people.passenger.id, content="My earbuds are gone")
    await people.amir.post(
        f"/support/cases/{saras}/notes", client_note_id=uuid.uuid4(), content="Called the driver"
    )

    answer = await people.amir.get(f"/support/cases/{saras}")

    assert answer.headers["cache-control"] == "no-store"
    case = answer.json()
    assert case["assigned_operator"] == {"id": str(people.sara.id), "full_name": "sara"}
    assert case["trip"]["passenger"]["full_name"] == "passenger"
    assert case["trip"]["vehicle"]["driver_name"] == "Driver"
    assert [message["content"] for message in case["messages"]] == ["My earbuds are gone"]
    assert [(note["author"]["full_name"], note["content"]) for note in case["notes"]] == [
        ("amir", "Called the driver")
    ]


async def test_accepting_makes_the_operator_responsible_and_tells_the_passenger(
    people: People, waiting: uuid.UUID
) -> None:
    answer = await people.sara.post(
        f"/support/cases/{waiting}/accept", client_action_id=uuid.uuid4()
    )

    assert answer.status_code == 200
    case = answer.json()
    assert (case["status"], case["assigned_operator"]["full_name"]) == ("in_progress", "sara")
    assert [(event["event_type"], event["actor"]["full_name"]) for event in case["events"]] == [
        ("accepted", "sara")
    ]
    assert [message["sender_type"] for message in case["messages"]] == ["system"]


async def test_two_operators_accept_at_once_and_only_one_may_answer(
    people: People, waiting: uuid.UUID, records: Records, connect: Connect
) -> None:
    path = f"/support/cases/{waiting}"
    both = (people.sara, people.amir)
    accepted = await at_once(
        await connect("app_user"),
        waiting,
        *(person.post(f"{path}/accept", client_action_id=uuid.uuid4()) for person in both),
    )

    assert sorted(answer.status_code for answer in accepted) == [200, 409]
    winner, loser = both if accepted[0].status_code == 200 else both[::-1]
    refused = next(answer for answer in accepted if answer.status_code == 409)
    assert code(refused) == "case_already_accepted"

    lost = await loser.post(f"{path}/replies", client_message_id=uuid.uuid4(), content="From loser")
    sent = await winner.post(
        f"{path}/replies", client_message_id=uuid.uuid4(), content="From winner"
    )
    assert (lost.status_code, code(lost)) == (403, "not_responsible")
    assert sent.status_code == 200

    assert await records.value("cases", "assigned_operator_id", waiting) == winner.id
    replies = await records.web.fetch(
        "SELECT sender_id, content FROM messages WHERE case_id = $1 AND sender_type = 'operator'",
        waiting,
    )
    assert [tuple(row) for row in replies] == [(winner.id, "From winner")]
    assert await count(records, "case_events", waiting) == 1


async def test_repeated_accept_changes_nothing(
    people: People, waiting: uuid.UUID, records: Records
) -> None:
    path, click = f"/support/cases/{waiting}/accept", uuid.uuid4()

    first = await people.sara.post(path, client_action_id=click)
    again = await people.sara.post(path, client_action_id=click)

    assert again.status_code == 200
    assert again.json() == first.json()
    assert await count(records, "case_events", waiting) == 1
    assert await count(records, "messages", waiting) == 1


async def test_same_click_sent_twice_at_once_accepts_once(
    people: People, waiting: uuid.UUID, records: Records, connect: Connect
) -> None:
    path, click = f"/support/cases/{waiting}/accept", uuid.uuid4()
    answers = await at_once(
        await connect("app_user"),
        waiting,
        *(people.sara.post(path, client_action_id=click) for _ in range(2)),
    )

    assert [answer.status_code for answer in answers] == [200, 200]
    assert await count(records, "case_events", waiting) == 1


async def test_id_of_another_click_is_refused(
    people: People, waiting: uuid.UUID, records: Records
) -> None:
    other, click = await records.case(status="waiting"), uuid.uuid4()
    await people.sara.post(f"/support/cases/{waiting}/accept", client_action_id=click)

    answer = await people.sara.post(f"/support/cases/{other}/accept", client_action_id=click)

    assert (answer.status_code, code(answer)) == (409, "duplicate_request")
    assert await records.value("cases", "status", other) == "waiting"


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"status": "assistant"}, "case_not_waiting"),
        ({"status": "in_progress"}, "case_already_accepted"),
        (
            {"status": "closed", "closed_at": FOUND_AT, "close_outcome": "delivered"},
            "case_closed",
        ),
    ],
)
async def test_only_a_waiting_case_can_be_accepted(
    people: People, records: Records, changes: dict[str, object], expected: str
) -> None:
    case = await records.case(**changes)
    answer = await people.sara.post(f"/support/cases/{case}/accept", client_action_id=uuid.uuid4())
    assert (answer.status_code, code(answer)) == (409, expected)


async def test_accepting_stops_the_reply_of_the_assistant(
    people: People, records: Records, database: Database
) -> None:
    trip = await records.trip(passenger_id=people.passenger.id)
    case = await records.case(trip_id=trip, status="assistant")
    other_reply, other_owner = await start_reply(database, records, await records.case())
    reply, owner = await start_reply(database, records, case)

    await people.passenger.post(f"/cases/{case}/operator-request", client_action_id=uuid.uuid4())
    await people.sara.get(f"/support/cases/{case}")
    async with database.background_sessions() as session, owned_run(session, owner):
        (await session.get_one(Message, reply)).content += " is it?"

    accepted = await people.sara.post(
        f"/support/cases/{case}/accept", client_action_id=uuid.uuid4()
    )
    assert accepted.status_code == 200

    async with database.background_sessions() as session:
        with pytest.raises(OwnershipLostError):
            async with owned_run(session, owner):
                pytest.fail("The assistant still owns its reply.")
    assert await records.value("messages", "status", reply) == "interrupted"
    assert await records.value("messages", "content", reply) == "What colour is it?"
    reason = await records.value("model_runs", "end_reason", owner.run_id)
    assert reason == "operator_took_over"
    assert await records.value("messages", "status", other_reply) == "streaming"
    assert await records.value("model_runs", "status", other_owner.run_id) == "running"


async def test_only_the_new_operator_may_answer_after_a_hand_off(
    people: People, saras: uuid.UUID, records: Records
) -> None:
    reservation = await records.reservation(await records.item(), saras)
    path = f"/support/cases/{saras}"
    before = (await people.sara.get(path)).json()

    answer = await people.sara.post(
        f"{path}/hand-off", client_action_id=uuid.uuid4(), to_operator_id=people.amir.id
    )

    assert answer.status_code == 200
    after = answer.json()
    assert after["assigned_operator"]["full_name"] == "amir"
    assert after["version"] > before["version"]
    event = after["events"][-1]
    assert (event["actor"]["full_name"], event["to_operator"]["full_name"]) == ("sara", "amir")
    assert await records.value("reservations", "status", reservation) == "active"

    sara = await people.sara.post(
        f"{path}/replies", client_message_id=uuid.uuid4(), content="Still me"
    )
    amir = await people.amir.post(
        f"{path}/replies", client_message_id=uuid.uuid4(), content="Now me"
    )
    back = await people.sara.post(
        f"{path}/hand-off", client_action_id=uuid.uuid4(), to_operator_id=people.sara.id
    )
    assert (sara.status_code, code(sara)) == (403, "not_responsible")
    assert amir.status_code == 200
    assert (back.status_code, code(back)) == (403, "not_responsible")


async def test_repeated_hand_off_does_not_take_the_case_back(
    people: People, saras: uuid.UUID, records: Records
) -> None:
    path = f"/support/cases/{saras}/hand-off"
    to_amir = {"client_action_id": uuid.uuid4(), "to_operator_id": people.amir.id}
    await people.sara.post(path, **to_amir)
    await people.amir.post(path, client_action_id=uuid.uuid4(), to_operator_id=people.sara.id)

    again = await people.sara.post(path, **to_amir)

    assert again.status_code == 200
    assert again.json()["assigned_operator"]["full_name"] == "sara"
    assert await count(records, "case_events", saras) == 2


async def test_hand_off_needs_another_active_operator(
    people: People, saras: uuid.UUID, records: Records
) -> None:
    inactive = await records.user("operator", is_active=False)
    expected = {
        people.sara.id: (409, "already_responsible"),
        people.passenger.id: (404, "operator_not_found"),
        inactive: (404, "operator_not_found"),
        uuid.uuid4(): (404, "operator_not_found"),
    }
    for target, refusal in expected.items():
        answer = await people.sara.post(
            f"/support/cases/{saras}/hand-off",
            client_action_id=uuid.uuid4(),
            to_operator_id=target,
        )
        assert (answer.status_code, code(answer)) == refusal
    assert await records.value("cases", "assigned_operator_id", saras) == people.sara.id


async def test_colleagues_are_active_operators_only(people: People, records: Records) -> None:
    await records.user("operator", is_active=False)
    answer = await people.sara.get("/support/operators")
    assert [person["full_name"] for person in answer.json()] == ["amir", "sara"]


async def test_every_operator_may_add_a_note_and_a_repeat_is_saved_once(
    people: People, saras: uuid.UUID
) -> None:
    path = f"/support/cases/{saras}"
    before = (await people.sara.get(path)).json()["version"]
    note = {"client_note_id": uuid.uuid4(), "content": "Called the driver"}

    first = await people.amir.post(f"{path}/notes", **note)
    again = await people.amir.post(f"{path}/notes", **note)

    assert (first.status_code, again.status_code) == (200, 200)
    assert first.json() == again.json()
    case = (await people.sara.get(path)).json()
    assert [saved["content"] for saved in case["notes"]] == ["Called the driver"]
    assert case["messages"] == []
    assert case["version"] > before


async def test_repeated_reply_is_saved_once_even_after_a_hand_off(
    people: People, saras: uuid.UUID, records: Records
) -> None:
    path = f"/support/cases/{saras}"
    reply = {"client_message_id": uuid.uuid4(), "content": "Any mark on it?"}
    first = await people.sara.post(f"{path}/replies", **reply)
    await people.sara.post(
        f"{path}/hand-off", client_action_id=uuid.uuid4(), to_operator_id=people.amir.id
    )

    again = await people.sara.post(f"{path}/replies", **reply)
    changed = await people.sara.post(f"{path}/replies", **{**reply, "content": "Other text"})

    assert again.status_code == 200
    assert again.json() == first.json()
    assert (changed.status_code, code(changed)) == (409, "duplicate_request")
    assert await count(records, "messages", saras) == 1


async def test_closed_case_takes_neither_notes_nor_replies(
    people: People, records: Records
) -> None:
    case = await records.case(
        status="closed",
        closed_at=FOUND_AT,
        close_outcome="delivered",
        assigned_operator_id=people.sara.id,
    )
    path = f"/support/cases/{case}"
    answers = [
        await people.sara.post(f"{path}/notes", client_note_id=uuid.uuid4(), content="x"),
        await people.sara.post(f"{path}/replies", client_message_id=uuid.uuid4(), content="x"),
        await people.sara.post(
            f"{path}/hand-off", client_action_id=uuid.uuid4(), to_operator_id=people.amir.id
        ),
    ]
    assert [(answer.status_code, code(answer)) for answer in answers] == [(409, "case_closed")] * 3


@pytest.mark.parametrize("content", ["", " \n ", "x" * 4001, "a\x00b"])
async def test_unusable_text_is_refused(people: People, saras: uuid.UUID, content: str) -> None:
    path = f"/support/cases/{saras}"
    for answer in (
        await people.sara.post(f"{path}/notes", client_note_id=uuid.uuid4(), content=content),
        await people.sara.post(f"{path}/replies", client_message_id=uuid.uuid4(), content=content),
    ):
        assert (answer.status_code, code(answer)) == (422, "invalid_request")


async def test_asking_for_an_operator_puts_the_case_on_the_waiting_list(
    people: People, records: Records
) -> None:
    trip = await records.trip(passenger_id=people.passenger.id)
    case = await records.case(trip_id=trip, status="assistant")
    path = f"/cases/{case}/operator-request"

    first = await people.passenger.post(path, client_action_id=uuid.uuid4())
    again = await people.passenger.post(path, client_action_id=uuid.uuid4())

    assert (first.status_code, again.status_code) == (200, 200)
    assert first.json() == again.json()
    assert set(first.json()) == {"id", "tracking_code", "status"}
    assert ids(await people.sara.get("/support/cases", list="waiting")) == [str(case)]
    assert await count(records, "case_events", case) == 1


async def test_asking_for_an_operator_hides_the_cases_of_others(
    people: People, records: Records
) -> None:
    trip = await records.trip(passenger_id=people.passenger.id)
    case = await records.case(trip_id=trip, status="assistant")

    stranger = await people.stranger.post(
        f"/cases/{case}/operator-request", client_action_id=uuid.uuid4()
    )
    operator = await people.sara.post(
        f"/cases/{case}/operator-request", client_action_id=uuid.uuid4()
    )

    assert (stranger.status_code, code(stranger)) == (404, "case_not_found")
    assert (operator.status_code, code(operator)) == (403, "passenger_required")
    assert await records.value("cases", "status", case) == "assistant"


async def test_asking_for_an_operator_keeps_the_responsible_one(
    people: People, saras: uuid.UUID, records: Records
) -> None:
    answer = await people.passenger.post(
        f"/cases/{saras}/operator-request", client_action_id=uuid.uuid4()
    )
    assert answer.json()["status"] == "in_progress"
    assert await records.value("cases", "assigned_operator_id", saras) == people.sara.id


async def test_closing_frees_every_reserved_item_and_hides_the_reason(
    people: People, saras: uuid.UUID, records: Records, engine_for: EngineFor
) -> None:
    items = [await records.item(), await records.item()]
    reservations = [await records.reservation(item, saras) for item in items]
    other = await records.reservation(await records.item())

    answer = await people.sara.post(
        f"/support/cases/{saras}/close", client_action_id=uuid.uuid4(), reason="Wrong colour"
    )

    assert answer.status_code == 200
    case = answer.json()
    assert (case["status"], case["close_outcome"]) == ("closed", "not_delivered")
    assert case["close_reason"] == "Wrong colour"
    assert case["closed_at"] is not None
    assert [
        (event["event_type"], event["reason"], event["actor"]["full_name"])
        for event in case["events"]
    ] == [
        ("reservation_cancelled", "Wrong colour", "sara"),
        ("reservation_cancelled", "Wrong colour", "sara"),
        ("closed", "Wrong colour", "sara"),
    ]
    assert len(case["messages"]) == 3
    assert not any("Wrong colour" in message["content"] for message in case["messages"])
    for reservation in reservations:
        assert await records.value("reservations", "status", reservation) == "cancelled"
        assert await records.value("reservations", "ended_by_id", reservation) == people.sara.id
    assert await records.value("reservations", "status", other) == "active"
    async with engine_for("app_readonly").connect() as connection:
        assert await find_problems(connection) == []
    for item in items:
        await records.reservation(item)
    assert ids(await people.amir.get("/support/cases", list="closed")) == [str(saras)]


async def test_repeated_close_does_not_cancel_the_next_reservation(
    people: People, saras: uuid.UUID, records: Records
) -> None:
    item = await records.item()
    await records.reservation(item, saras)
    path = f"/support/cases/{saras}/close"
    action = {"client_action_id": uuid.uuid4(), "reason": "No match"}

    first = await people.sara.post(path, **action)
    next_reservation = await records.reservation(item)
    again = await people.sara.post(path, **action)
    changed = await people.sara.post(path, **{**action, "reason": "Another"})

    assert (first.status_code, again.status_code) == (200, 200)
    assert again.json() == first.json()
    assert (changed.status_code, code(changed)) == (409, "duplicate_request")
    assert await records.value("reservations", "status", next_reservation) == "active"
    assert await count(records, "case_events", saras) == 2


async def test_only_the_responsible_operator_may_close(
    people: People, saras: uuid.UUID, waiting: uuid.UUID, records: Records
) -> None:
    for operator, case in ((people.amir, saras), (people.sara, waiting)):
        answer = await operator.post(
            f"/support/cases/{case}/close", client_action_id=uuid.uuid4(), reason="x"
        )
        assert (answer.status_code, code(answer)) == (403, "not_responsible")
        assert await records.value("cases", "closed_at", case) is None


@pytest.mark.parametrize("reason", ["", "   "])
async def test_closing_needs_a_reason(people: People, saras: uuid.UUID, reason: str) -> None:
    answer = await people.sara.post(
        f"/support/cases/{saras}/close", client_action_id=uuid.uuid4(), reason=reason
    )
    assert (answer.status_code, code(answer)) == (422, "invalid_request")


async def test_two_closes_at_once_close_once(
    people: People, saras: uuid.UUID, records: Records, connect: Connect
) -> None:
    await records.reservation(await records.item(), saras)
    path = f"/support/cases/{saras}/close"
    answers = await at_once(
        await connect("app_user"),
        saras,
        *(people.sara.post(path, client_action_id=uuid.uuid4(), reason="x") for _ in range(2)),
    )
    assert sorted(answer.status_code for answer in answers) == [200, 409]
    assert await count(records, "case_events", saras) == 2


async def test_error_while_closing_leaves_the_reservation_active(
    people: People, saras: uuid.UUID, records: Records, monkeypatch: pytest.MonkeyPatch
) -> None:
    reservation = await records.reservation(await records.item(), saras)

    async def fail(*_: object) -> None:
        raise ConflictError("test_failure", "Stopped before the end.")

    monkeypatch.setattr(service, "_load_detail", fail)
    answer = await people.sara.post(
        f"/support/cases/{saras}/close", client_action_id=uuid.uuid4(), reason="x"
    )

    assert code(answer) == "test_failure"
    assert await records.value("cases", "status", saras) == "in_progress"
    assert await records.value("reservations", "status", reservation) == "active"
    assert await count(records, "case_events", saras) == 0
    assert await count(records, "messages", saras) == 0
