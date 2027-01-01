"""Passenger trip history through the API."""

from datetime import timedelta

import httpx
import pytest

from app.core.passwords import hash_password
from tests.db.auth import PASSWORD, bearer, sign_in
from tests.db.records import FOUND_AT, Records


@pytest.mark.usefixtures("accounts")
async def test_trip_list_is_scoped_to_the_signed_in_passenger(
    api_client: httpx.AsyncClient, records: Records
) -> None:
    first = await records.owner.fetchval("SELECT id FROM users WHERE username = 'passenger'")
    second = await records.user(
        "passenger", username="second", password_hash=await hash_password(PASSWORD)
    )
    vehicle = await records.vehicle()
    own_trip = await records.trip(passenger_id=first, vehicle_id=vehicle)
    latest_trip = await records.trip(passenger_id=first, vehicle_id=vehicle, ended_at=FOUND_AT)
    await records.case(trip_id=own_trip)
    await records.case(trip_id=own_trip, status="waiting")
    other_trip = await records.trip(
        passenger_id=second, vehicle_id=vehicle, ended_at=FOUND_AT + timedelta(hours=1)
    )

    answer = await api_client.get(
        "/api/v1/trips",
        headers=bearer(await sign_in(api_client, "passenger")),
        params={"passenger_id": str(second)},
    )
    assert answer.status_code == 200
    assert [trip["id"] for trip in answer.json()] == [str(latest_trip), str(own_trip)]
    assert [trip["case_count"] for trip in answer.json()] == [0, 2]
    assert answer.headers["cache-control"] == "no-store"
    second_answer = await api_client.get(
        "/api/v1/trips", headers=bearer(await sign_in(api_client, "second"))
    )
    assert second_answer.status_code == 200
    assert [trip["id"] for trip in second_answer.json()] == [str(other_trip)]


@pytest.mark.usefixtures("accounts")
async def test_trip_list_requires_a_passenger_account(api_client: httpx.AsyncClient) -> None:
    assert (await api_client.get("/api/v1/trips")).status_code == 401
    operator = await sign_in(api_client, "operator")
    assert (await api_client.get("/api/v1/trips", headers=bearer(operator))).status_code == 403
    passenger = await sign_in(api_client, "passenger")
    answer = await api_client.get("/api/v1/trips", headers=bearer(passenger))
    assert answer.status_code == 200
    assert answer.json() == []
