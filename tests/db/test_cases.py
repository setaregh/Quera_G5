"""Passenger case creation through the API."""

import asyncio
import uuid

import httpx
import pytest

from tests.db.auth import bearer, sign_in
from tests.db.records import Records


@pytest.mark.usefixtures("accounts")
async def test_passenger_creates_case_with_opening_message(
    api_client: httpx.AsyncClient, records: Records
) -> None:
    passenger_id = await records.owner.fetchval("SELECT id FROM users WHERE username = 'passenger'")
    trip_id = await records.trip(passenger_id=passenger_id, vehicle_id=await records.vehicle())
    headers = bearer(await sign_in(api_client, "passenger"))
    report = {
        "trip_id": str(trip_id),
        "item_type": "bag",
        "summary": "  A blue backpack with a broken zipper.  ",
        "client_message_id": str(uuid.uuid4()),
    }

    answer, retry = await asyncio.gather(
        api_client.post("/api/v1/cases", headers=headers, json=report),
        api_client.post("/api/v1/cases", headers=headers, json=report),
    )

    assert answer.status_code == retry.status_code == 201
    assert answer.headers["cache-control"] == "no-store"
    case = answer.json()
    assert case == retry.json()
    assert case["trip_id"] == str(trip_id)
    assert case["item_type"] == "bag"
    assert case["status"] == "assistant"
    assert case["tracking_code"].startswith("C-")

    changed = await api_client.post(
        "/api/v1/cases", headers=headers, json={**report, "summary": "A black briefcase."}
    )
    assert changed.status_code == 409
    assert await records.owner.fetchval("SELECT count(*) FROM cases") == 1
    saved = await records.owner.fetchrow(
        """
        SELECT c.last_message_seq, m.seq, m.sender_id, m.sender_type, m.content, m.status
        FROM cases c JOIN messages m ON m.case_id = c.id WHERE c.id = $1
        """,
        uuid.UUID(case["id"]),
    )
    assert saved is not None
    assert tuple(saved) == (1, 1, passenger_id, "passenger", report["summary"].strip(), "complete")
    assert await records.owner.fetchval("SELECT count(*) FROM messages") == 1

    report_without_retry_id = {"trip_id": str(trip_id), "item_type": "keys", "summary": "Two keys."}
    another = await api_client.post("/api/v1/cases", headers=headers, json=report_without_retry_id)
    assert another.status_code == 201
    assert another.json()["id"] != case["id"]


@pytest.mark.usefixtures("accounts")
async def test_case_creation_requires_a_passenger_and_their_own_trip(
    api_client: httpx.AsyncClient, records: Records
) -> None:
    other_passenger = await records.user("passenger")
    trip_id = await records.trip(passenger_id=other_passenger, vehicle_id=await records.vehicle())
    report = {"trip_id": str(trip_id), "item_type": "keys", "summary": "Two keys on a red ring."}

    assert (await api_client.post("/api/v1/cases", json=report)).status_code == 401
    operator = bearer(await sign_in(api_client, "operator"))
    forbidden = await api_client.post("/api/v1/cases", headers=operator, json=report)
    assert forbidden.status_code == 403
    passenger = bearer(await sign_in(api_client, "passenger"))
    for unavailable_trip in (trip_id, uuid.uuid4()):
        answer = await api_client.post(
            "/api/v1/cases", headers=passenger, json={**report, "trip_id": str(unavailable_trip)}
        )
        assert answer.status_code == 404
        assert answer.json()["error"]["code"] == "trip_not_found"
    assert await records.owner.fetchval("SELECT count(*) FROM cases") == 0


@pytest.mark.usefixtures("accounts")
async def test_case_creation_rejects_an_invalid_type_or_summary(
    api_client: httpx.AsyncClient, records: Records
) -> None:
    passenger = bearer(await sign_in(api_client, "passenger"))
    report = {"trip_id": str(uuid.uuid4()), "item_type": "phone", "summary": "A black phone."}
    for invalid in (
        {"item_type": "unknown"},
        {"summary": "  \n "},
        {"summary": "a" * 4001},
        {"summary": "a\x00b"},
    ):
        answer = await api_client.post(
            "/api/v1/cases", headers=passenger, json={**report, **invalid}
        )
        assert answer.status_code == 422
        assert answer.json()["error"]["code"] == "invalid_request"
    assert await records.owner.fetchval("SELECT count(*) FROM cases") == 0
