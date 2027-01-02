from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

import httpx
import pytest

from app.core.config import WebSettings
from app.core.passwords import hash_password
from app.main import create_app
from app.modules.reservations.service import CANCELLED_MESSAGE, DELIVERED_MESSAGE
from tests.db.auth import PASSWORD, bearer, sign_in
from tests.db.records import FOUND_AT, Records
from tests.web import running


@dataclass
class Person:
    id: uuid.UUID
    client: httpx.AsyncClient
    headers: dict[str, str]

    async def get(self, path: str, **query: str) -> httpx.Response:
        return await self.client.get(f"/api/v1{path}", headers=self.headers, params=query)

    async def post(self, path: str, body: dict[str, Any]) -> httpx.Response:
        return await self.client.post(f"/api/v1{path}", headers=self.headers, json=body)

    async def item(self, item_id: uuid.UUID) -> Any:  # noqa: ANN401
        answer = await self.get(f"/items/{item_id}")
        assert answer.status_code == 200, answer.text
        return answer.json()

    async def codes(self, **query: str) -> list[list[str]]:
        answer = await self.get("/items", **query)
        assert answer.status_code == 200, answer.text
        assert answer.headers["x-total-count"] == str(len(answer.json()))
        return [[report["tracking_code"] for report in item["reports"]] for item in answer.json()]

    async def reserve(
        self, case: uuid.UUID, item: uuid.UUID, seen: uuid.UUID | None = None
    ) -> httpx.Response:
        body = {"item_id": str(item), "reserve_reason": "x", "client_action_id": str(uuid.uuid4())}
        if seen is not None:
            body["last_seen_message_id"] = str(seen)
        return await self.post(f"/cases/{case}/reservations", body)

    async def merge(
        self, item: uuid.UUID, other: uuid.UUID, action: uuid.UUID | None = None
    ) -> httpx.Response:
        body = {"other_item_id": str(other), "client_action_id": str(action or uuid.uuid4())}
        return await self.post(f"/items/{item}/merge", body)


@dataclass
class World:
    sara: Person
    amir: Person
    rider: Person
    records: Records
    car: uuid.UUID
    second_car: uuid.UUID
    f71: uuid.UUID
    f82: uuid.UUID
    f93: uuid.UUID

    async def case(self, owner: Person, text: str = "black case", **changes: object) -> uuid.UUID:
        car = changes.pop("vehicle_id", self.car)
        ended = changes.pop("ended_at", FOUND_AT - timedelta(minutes=30))
        trip = await self.records.trip(
            vehicle_id=car, ended_at=ended, started_at=FOUND_AT - timedelta(days=9)
        )
        values: dict[str, object] = {"trip_id": trip, "assigned_operator_id": owner.id}
        case = await self.records.case(**{**values, **changes})
        await self.records.message(case, content=text)
        return case


def code(answer: httpx.Response) -> str:
    return str(answer.json()["error"]["code"])


@pytest.fixture
async def world(records: Records, web_settings: WebSettings) -> AsyncIterator[World]:
    hashed = await hash_password(PASSWORD)
    async with running(create_app(web_settings)) as client:

        async def person(role: str, name: str) -> Person:
            user = await records.user(role, username=name, password_hash=hashed)
            return Person(user, client, bearer(await sign_in(client, name)))

        car = await records.vehicle(plate="۱۲ب۳۴۵ ایران ۲۲", model="پژو ۴۰۵", color="نقره‌ای")
        second_car = await records.vehicle(plate="۳۵ج۹۷۲ ایران ۴۴", model="پراید", color="مشکی")

        async def item(tracking_code: str, vehicle: uuid.UUID, **changes: object) -> uuid.UUID:
            found = await records.item()
            await records.report(found, tracking_code=tracking_code, vehicle_id=vehicle, **changes)
            return found

        yield World(
            sara=await person("operator", "sara"),
            amir=await person("operator", "amir"),
            rider=await person("passenger", "rider"),
            records=records,
            car=car,
            second_car=second_car,
            f71=await item(
                "F-71", car, description="کیس مشکی با بند قهوه‌ای", private_mark="blue triangle"
            ),
            f82=await item("F-82", car, description="کیس مشکی", private_mark="triangle below"),
            f93=await item("F-93", second_car, item_type="bag"),
        )


async def test_items_are_found_by_code_car_type_and_status(world: World) -> None:
    sara = world.sara
    assert await sara.codes() == [["F-93"], ["F-82"], ["F-71"]]
    for typed in ("F-71", "f-71", " 71 ", "\u06f7\u06f1"):
        assert await sara.codes(tracking_code=typed) == [["F-71"]]
    assert await sara.codes(tracking_code="C-71") == []
    for typed in ("۳۵ج", "35ج972", "پراید", "مشكی"):
        assert await sara.codes(vehicle=typed) == [["F-93"]]
    assert await sara.codes(vehicle="پژو", item_type="earbuds") == [["F-82"], ["F-71"]]
    assert await sara.codes(vehicle="پژو", item_type="bag") == []

    assert (await sara.reserve(await world.case(sara), world.f71)).status_code == 201
    assert await sara.codes(status="reserved") == [["F-71"]]
    assert await sara.codes(status="free") == [["F-93"], ["F-82"]]
    assert await sara.codes(status="delivered") == []

    page = await sara.get("/items", limit="1", offset="1")
    assert page.headers["x-total-count"] == "3"
    assert page.json()[0]["reports"][0]["tracking_code"] == "F-82"


async def test_only_operators_see_items_and_private_marks(world: World) -> None:
    detail = await world.amir.item(world.f71)
    assert detail["reports"][0]["private_mark"] == "blue triangle"
    assert "blue triangle" not in (await world.amir.get("/items")).text
    body = {"other_item_id": str(world.f82), "client_action_id": str(uuid.uuid4())}
    for headers, status in ((world.rider.headers, 403), ({}, 401)):
        stranger = Person(world.rider.id, world.rider.client, headers)
        for path in ("/items", f"/items/{world.f71}"):
            assert (await stranger.get(path)).status_code == status
        assert (await stranger.post(f"/items/{world.f71}/merge", body)).status_code == status
    assert code(await world.sara.get(f"/items/{uuid.uuid4()}")) == "item_not_found"


async def test_similar_cases_come_first_and_say_why(world: World) -> None:
    sara = world.sara
    other_type = await world.case(sara, "blue bag", item_type="bag")
    similar = await world.case(sara, "کيس مشكی با بند قهوهای")
    old = await world.case(sara, "کیس", ended_at=FOUND_AT - timedelta(days=3))
    await world.case(sara, "کیس مشکی", vehicle_id=world.second_car)
    await world.case(
        sara,
        status="closed",
        assigned_operator_id=None,
        close_outcome="delivered",
        closed_at=FOUND_AT,
    )
    late = await world.records.trip(
        vehicle_id=world.car,
        started_at=FOUND_AT + timedelta(hours=1),
        ended_at=FOUND_AT + timedelta(hours=2),
    )
    await world.records.message(await world.records.case(trip_id=late))

    matches = (await sara.item(world.f71))["matches"]
    assert [match["id"] for match in matches] == [str(similar), str(old), str(other_type)]
    best, older, bag = matches
    assert best["reasons"] == ["same_vehicle", "same_type", "same_day", "shared_words"]
    assert best["shared_words"] == ["بند", "قهوه‌ای", "مشکی", "کیس"]
    assert best["description"] == "کيس مشكی با بند قهوهای"
    assert best["vehicle"]["model"] == "پژو ۴۰۵"
    assert older["reasons"] == ["same_vehicle", "same_type", "shared_words"]
    assert bag["reasons"] == ["same_vehicle", "same_day"]


async def test_item_without_a_match_is_kept(world: World) -> None:
    assert (await world.sara.item(world.f93))["matches"] == []
    assert ["F-93"] in await world.sara.codes()


def correction(world: World, **changes: object) -> dict[str, Any]:
    return {
        "item_version": 1,
        "vehicle_id": str(world.second_car),
        "item_type": "bag",
        "description": "brown bag",
        "found_place": "trunk",
        "found_at": FOUND_AT.isoformat(),
        "private_mark": "torn lining",
        **changes,
    }


async def test_corrected_report_changes_the_matches(world: World) -> None:
    sara = world.sara
    case = await world.case(sara, "brown bag", item_type="bag", vehicle_id=world.second_car)
    before = await sara.item(world.f71)
    assert before["matches"] == []
    report = before["reports"][0]["id"]
    path = f"/driver-reports/{report}/edit"

    changed = await sara.post(path, correction(world))
    assert changed.status_code == 200, changed.text
    after = changed.json()
    assert after["reports"][0]["private_mark"] == "torn lining"
    assert after["reports"][0]["vehicle"]["id"] == str(world.second_car)
    assert [match["id"] for match in after["matches"]] == [str(case)]
    assert after["version"] > before["version"]

    again = await sara.post(path, correction(world))
    assert (again.status_code, again.json()) == (200, after)
    stale = await world.amir.post(path, correction(world, description="red bag"))
    assert (stale.status_code, code(stale)) == (409, "item_changed")
    missing = correction(world, item_version=after["version"], vehicle_id=str(uuid.uuid4()))
    assert code(await sara.post(path, missing)) == "vehicle_not_found"
    assert code(await sara.post(f"/driver-reports/{uuid.uuid4()}/edit", missing)) == (
        "report_not_found"
    )
    future = correction(world, found_at="2999-01-01T00:00:00Z")
    assert (await sara.post(path, future)).status_code == 422


async def test_registration_can_be_repeated_after_a_correction(world: World) -> None:
    body = correction(world, client_report_id=str(uuid.uuid4()))
    del body["item_version"]
    first = await world.sara.post("/driver-reports", body)
    assert first.status_code == 201, first.text
    edited = correction(world, description="red bag")
    path = f"/driver-reports/{first.json()['id']}/edit"
    assert (await world.sara.post(path, edited)).status_code == 200
    again = await world.sara.post("/driver-reports", body)
    assert (again.status_code, again.json()) == (201, first.json())


async def test_merged_codes_lead_to_one_item_and_one_reservation(world: World) -> None:
    sara, amir, records = world.sara, world.amir, world.records
    case14, case15 = await world.case(sara), await world.case(amir)
    assert (await sara.reserve(case14, world.f71)).status_code == 201
    old_page = await amir.item(world.f82)
    assert old_page["status"] == "free"

    action = uuid.uuid4()
    merged = await sara.merge(world.f82, world.f71, action)
    assert merged.status_code == 200, merged.text
    assert merged.json()["id"] == str(world.f71)
    again = await sara.merge(world.f82, world.f71, action)
    assert (again.status_code, again.json()) == (200, merged.json())
    assert code(await sara.merge(world.f82, world.f93, action)) == "duplicate_request"

    refused = await amir.reserve(case15, uuid.UUID(old_page["id"]))
    assert refused.status_code == 409
    for typed in ("F-71", "F-82"):
        (found,) = (await sara.get("/items", tracking_code=typed)).json()
        assert found["id"] == str(world.f71)
        assert [report["tracking_code"] for report in found["reports"]] == ["F-71", "F-82"]
        assert found["reservation"]["case"]["id"] == str(case14)
    (other,) = (await sara.get("/items", tracking_code="F-93")).json()
    assert (other["id"], other["status"]) == (str(world.f93), "free")
    assert (await sara.item(world.f82))["id"] == str(world.f71)

    live = await records.web.fetch("SELECT case_id FROM reservations WHERE status <> 'cancelled'")
    assert [row["case_id"] for row in live] == [case14]
    assert await records.value("found_items", "merged_into_id", world.f82) == world.f71
    assert await records.value("found_items", "merged_into_id", world.f93) is None
    assert await records.value("cases", "status", case15) == "in_progress"
    events = await records.web.fetchval(
        "SELECT count(*) FROM case_events WHERE event_type = 'items_merged'"
    )
    assert events == 1


async def test_two_reserved_items_merge_only_after_one_is_cancelled(world: World) -> None:
    sara, amir, records = world.sara, world.amir, world.records
    case14, case15 = await world.case(sara), await world.case(amir)
    assert (await sara.reserve(case14, world.f71)).status_code == 201
    second = (await amir.reserve(case15, world.f82)).json()["id"]

    refused = await sara.merge(world.f71, world.f82)
    assert (refused.status_code, code(refused)) == (409, "both_items_reserved")
    assert await records.value("found_items", "merged_into_id", world.f71) is None
    assert await records.value("found_items", "merged_into_id", world.f82) is None
    assert await sara.codes(status="reserved") == [["F-82"], ["F-71"]]

    cancel = {"reason": "wrong strap", "client_action_id": str(uuid.uuid4())}
    path = f"/cases/{case15}/reservations/{second}/cancel"
    assert (await amir.post(path, cancel)).status_code == 200
    merged = (await sara.merge(world.f71, world.f82)).json()
    assert merged["reservation"]["case"]["id"] == str(case14)
    (past,) = merged["past_reservations"]
    assert (past["id"], past["cancel_reason"]) == (second, "wrong strap")


async def test_third_code_and_earlier_merges_follow_to_the_last_item(world: World) -> None:
    sara = world.sara
    assert (await sara.merge(world.f71, world.f82)).status_code == 200
    merged = await sara.merge(world.f93, world.f71)
    assert merged.json()["id"] == str(world.f93)
    assert await sara.codes() == [["F-71", "F-82", "F-93"]]
    assert (await sara.item(world.f82))["id"] == str(world.f93)
    assert code(await sara.merge(world.f82, world.f93)) == "item_changed"
    assert code(await sara.merge(world.f93, world.f93)) == "same_item"


async def test_opposite_merges_at_once_leave_one_item(world: World) -> None:
    answers = await asyncio.gather(
        world.sara.merge(world.f71, world.f82), world.amir.merge(world.f82, world.f71)
    )
    assert sorted(answer.status_code for answer in answers) == [200, 409]
    assert len(await world.sara.codes(vehicle="پژو")) == 1


async def test_item_is_reserved_only_after_the_newest_message_was_seen(world: World) -> None:
    case = await world.case(world.sara)
    match = (await world.sara.item(world.f71))["matches"][0]
    seen = uuid.UUID(match["last_message"]["id"])
    await world.records.message(case, seq=999, content="It is navy blue")

    refused = await world.sara.reserve(case, world.f71, seen)
    assert (refused.status_code, code(refused)) == (409, "new_passenger_message")
    match = (await world.sara.item(world.f71))["matches"][0]
    assert match["last_message"]["content"] == "It is navy blue"
    seen = uuid.UUID(match["last_message"]["id"])
    assert (await world.sara.reserve(case, world.f71, seen)).status_code == 201


async def test_delivery_frees_the_other_item_of_the_case(world: World) -> None:
    sara, records = world.sara, world.records
    case = await world.case(sara)
    first = (await sara.reserve(case, world.f71)).json()["id"]
    assert (await sara.reserve(case, world.f93)).status_code == 201
    page = (await sara.get(f"/support/cases/{case}")).json()
    held = [r["item"]["reports"][0]["tracking_code"] for r in page["reservations"]]
    assert sorted(held) == ["F-71", "F-93"]

    path = f"/cases/{case}/reservations/{first}/deliver"
    delivered = await sara.post(path, {"client_action_id": str(uuid.uuid4())})
    assert delivered.status_code == 200, delivered.text
    assert await sara.codes(status="delivered") == [["F-71"]]
    assert await sara.codes(status="free") == [["F-93"], ["F-82"]]
    assert await records.value("cases", "status", case) == "closed"
    told = await records.web.fetch(
        "SELECT content FROM messages WHERE case_id = $1 AND sender_type = 'system' "
        "ORDER BY seq DESC LIMIT 2",
        case,
    )
    assert [row["content"] for row in told] == [DELIVERED_MESSAGE, CANCELLED_MESSAGE]


async def test_new_report_goes_all_the_way_to_delivery(world: World) -> None:
    sara, rider = world.sara, world.rider
    trip = await world.records.trip(passenger_id=rider.id, vehicle_id=world.second_car)
    report = {
        "trip_id": str(trip),
        "item_type": "wallet",
        "summary": "کیف پول چرمی قهوه‌ای",
        "client_message_id": str(uuid.uuid4()),
    }
    case = (await rider.post("/cases", report)).json()["id"]
    action = {"client_action_id": str(uuid.uuid4())}
    assert (await rider.post(f"/cases/{case}/operator-request", action)).status_code == 200
    assert (await sara.post(f"/support/cases/{case}/accept", action)).status_code == 200
    found = correction(
        world, client_report_id=str(uuid.uuid4()), item_type="wallet", description="کیف پول قهوه‌ای"
    )
    del found["item_version"]
    registered = (await sara.post("/driver-reports", found)).json()
    item = uuid.UUID(registered["original_item_id"])
    (match,) = (await sara.item(item))["matches"]
    assert match["id"] == case
    seen = uuid.UUID(match["last_message"]["id"])
    reservation = (await sara.reserve(uuid.UUID(case), item, seen)).json()["id"]
    path = f"/cases/{case}/reservations/{reservation}/deliver"
    assert (await sara.post(path, action)).status_code == 200

    chat = (await rider.get(f"/cases/{case}")).json()
    assert (chat["status"], chat["messages"][-1]["content"]) == ("closed", DELIVERED_MESSAGE)
    assert "torn lining" not in str(chat)
    assert (await sara.item(item))["status"] == "delivered"
