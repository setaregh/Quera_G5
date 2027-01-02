from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import WebSettings
from app.core.passwords import hash_password
from app.db.history import record_event
from app.main import create_app
from app.models import Case, CaseEvent
from app.modules.reservations import service
from tests.db.auth import PASSWORD, bearer, sign_in
from tests.db.connections import eventually
from tests.db.records import Records
from tests.web import running


@dataclass
class Operator:
    client: httpx.AsyncClient
    headers: dict[str, str]
    case: uuid.UUID
    id: uuid.UUID

    async def post(self, path: str, **body: object) -> httpx.Response:
        values = {name: str(value) for name, value in body.items()}
        return await self.client.post(
            f"/api/v1/cases/{self.case}/reservations{path}", json=values, headers=self.headers
        )

    async def reserve(self, item: uuid.UUID) -> str:
        answer = await self.post(
            "", item_id=item, reserve_reason="The mark matches", client_action_id=uuid.uuid4()
        )
        assert answer.status_code == 201, answer.text
        return str(answer.json()["id"])


@pytest.fixture
async def client(records: Records, web_settings: WebSettings) -> AsyncIterator[httpx.AsyncClient]:
    async with running(create_app(web_settings)) as browser:
        yield browser


async def operator(client: httpx.AsyncClient, records: Records, name: str) -> Operator:
    user = await records.user(username=name, password_hash=await hash_password(PASSWORD))
    case = await records.case(assigned_operator_id=user)
    return Operator(client, bearer(await sign_in(client, name)), case, user)


@pytest.fixture
async def sara(client: httpx.AsyncClient, records: Records) -> Operator:
    return await operator(client, records, "sara")


@pytest.fixture
async def amir(client: httpx.AsyncClient, records: Records) -> Operator:
    return await operator(client, records, "amir")


def code(answer: httpx.Response) -> str:
    return str(answer.json()["error"]["code"])


async def history(records: Records, case: uuid.UUID) -> list[str]:
    rows = await records.web.fetch(
        "SELECT event_type FROM case_events WHERE case_id = $1 ORDER BY created_at, id", case
    )
    return [row["event_type"] for row in rows]


async def chat(records: Records, case: uuid.UUID) -> list[str]:
    rows = await records.web.fetch(
        "SELECT content FROM messages WHERE case_id = $1 ORDER BY seq", case
    )
    return [row["content"] for row in rows]


async def live_reservations(records: Records, item: uuid.UUID) -> list[uuid.UUID]:
    rows = await records.web.fetch(
        "SELECT case_id FROM reservations WHERE item_id = $1 AND status <> 'cancelled'", item
    )
    return [row["case_id"] for row in rows]


async def test_two_operators_reserve_one_item_at_once(
    sara: Operator, amir: Operator, records: Records
) -> None:
    item = await records.item()

    async def both_wait() -> bool:
        waiting = await records.owner.fetchval("SELECT count(*) FROM pg_locks WHERE NOT granted")
        return bool(waiting == 2)

    async with asyncio.TaskGroup() as group, records.owner.transaction():
        await records.owner.execute("SELECT id FROM found_items WHERE id = $1 FOR UPDATE", item)
        requests = {
            person.case: group.create_task(
                person.post(
                    "", item_id=item, reserve_reason="It matches", client_action_id=uuid.uuid4()
                )
            )
            for person in (sara, amir)
        }
        await eventually(both_wait)

    answers = {case: request.result() for case, request in requests.items()}
    (winner,) = [case for case, answer in answers.items() if answer.status_code == 201]
    (loser,) = [case for case, answer in answers.items() if answer.status_code == 409]
    assert code(answers[loser]) == "item_already_reserved"
    assert await live_reservations(records, item) == [winner]
    assert await records.value("cases", "status", loser) == "in_progress"
    assert await history(records, loser) == []
    assert await chat(records, loser) == []


async def test_repeated_reserve_returns_the_first_reservation(
    sara: Operator, records: Records
) -> None:
    item = await records.item()
    request = {
        "item_id": item,
        "reserve_reason": "The mark matches",
        "client_action_id": uuid.uuid4(),
    }
    first = await sara.post("", **request)
    again = await sara.post("", **request)

    assert (first.status_code, again.status_code) == (201, 201)
    assert again.json() == first.json()
    assert await history(records, sara.case) == ["reserved"]
    assert await chat(records, sara.case) == [service.RESERVED_MESSAGE]

    for change in ({"reserve_reason": "Another"}, {"item_id": await records.item()}):
        refused = await sara.post("", **{**request, **change})
        assert (refused.status_code, code(refused)) == (409, "duplicate_request")
    assert await history(records, sara.case) == ["reserved"]


async def test_repeated_cancel_keeps_the_next_reservation(
    sara: Operator, amir: Operator, records: Records
) -> None:
    item = await records.item()
    path = f"/{await sara.reserve(item)}/cancel"
    request = {"reason": "The colour is different", "client_action_id": uuid.uuid4()}

    first = await sara.post(path, **request)
    await amir.reserve(item)
    again = await sara.post(path, **request)
    changed = await sara.post(path, **{**request, "reason": "Another"})

    assert (first.status_code, again.status_code) == (200, 200)
    assert again.json() == first.json()
    assert (changed.status_code, code(changed)) == (409, "duplicate_request")
    assert await live_reservations(records, item) == [amir.case]
    assert await history(records, sara.case) == ["reserved", "reservation_cancelled"]
    assert await chat(records, sara.case) == [service.RESERVED_MESSAGE, service.CANCELLED_MESSAGE]


async def test_repeated_cancel_after_a_hand_off_gives_the_same_answer(
    sara: Operator, amir: Operator, records: Records
) -> None:
    path = f"/{await sara.reserve(await records.item())}/cancel"
    request = {"reason": "The colour is different", "client_action_id": uuid.uuid4()}
    first = await sara.post(path, **request)
    await records.set("cases", sara.case, assigned_operator_id=amir.id)

    again = await sara.post(path, **request)
    new_click = await sara.post(path, **{**request, "client_action_id": uuid.uuid4()})

    assert (again.status_code, again.json()) == (200, first.json())
    assert new_click.status_code == 403


async def test_repeated_delivery_is_saved_once(sara: Operator, records: Records) -> None:
    item = await records.item()
    reservation = await sara.reserve(item)
    path = f"/{reservation}/deliver"
    request = {"client_action_id": uuid.uuid4()}

    first = await sara.post(path, **request)
    again = await sara.post(path, **request)
    new_click = await sara.post(path, client_action_id=uuid.uuid4())

    assert (first.status_code, again.status_code) == (200, 200)
    assert again.json() == first.json()
    assert new_click.status_code == 409
    assert await records.value("cases", "status", sara.case) == "closed"
    assert await records.value("reservations", "status", uuid.UUID(reservation)) == "delivered"
    assert sorted(await history(records, sara.case)) == ["closed", "delivered", "reserved"]
    assert await chat(records, sara.case) == [service.RESERVED_MESSAGE, service.DELIVERED_MESSAGE]


async def test_two_delivery_clicks_at_once_are_saved_once(sara: Operator, records: Records) -> None:
    path = f"/{await sara.reserve(await records.item())}/deliver"
    request = {"client_action_id": uuid.uuid4()}

    async def both_wait() -> bool:
        waiting = await records.owner.fetchval("SELECT count(*) FROM pg_locks WHERE NOT granted")
        return bool(waiting == 2)

    async with asyncio.TaskGroup() as group, records.owner.transaction():
        await records.owner.execute("SELECT id FROM cases WHERE id = $1 FOR UPDATE", sara.case)
        clicks = [group.create_task(sara.post(path, **request)) for _ in range(2)]
        await eventually(both_wait)

    first, second = (click.result() for click in clicks)
    assert (first.status_code, second.status_code) == (200, 200)
    assert first.json() == second.json()
    assert sorted(await history(records, sara.case)) == ["closed", "delivered", "reserved"]


async def test_error_in_the_middle_of_a_delivery_changes_nothing(
    sara: Operator, records: Records, monkeypatch: pytest.MonkeyPatch
) -> None:
    item = await records.item()
    reservation = await sara.reserve(item)
    path = f"/{reservation}/deliver"
    request = {"client_action_id": uuid.uuid4()}
    saved = []

    async def save_then_fail(
        session: AsyncSession, case: Case, event: CaseEvent, *, tell_passenger: str | None
    ) -> None:
        await record_event(session, case, event, tell_passenger=tell_passenger)
        saved.append(event.event_type)
        raise RuntimeError("The backend stopped in the middle of a delivery.")

    with monkeypatch.context() as broken:
        broken.setattr(service, "record_event", save_then_fail)
        failed = await sara.post(path, **request)

    assert failed.status_code == 500
    assert saved == ["delivered"]
    assert await records.value("reservations", "status", uuid.UUID(reservation)) == "active"
    assert await records.value("cases", "status", sara.case) == "in_progress"
    assert await history(records, sara.case) == ["reserved"]
    assert await chat(records, sara.case) == [service.RESERVED_MESSAGE]

    assert (await sara.post(path, **request)).status_code == 200
    assert await records.value("cases", "status", sara.case) == "closed"
