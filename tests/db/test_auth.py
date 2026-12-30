"""Authentication through the API and the real web database role."""

from collections.abc import AsyncIterator
from datetime import timedelta

import httpx
import pytest
from fastapi import FastAPI

from app.core.background import BackgroundWork
from app.core.config import WebSettings
from app.core.passwords import hash_password
from app.db.engine import Database
from app.dependencies import Resources, provide
from app.main import create_app
from app.modules.auth.dependencies import CurrentOperator
from app.modules.auth.schemas import UserResponse
from tests.db.records import FOUND_AT, Records
from tests.web import browser

PASSWORD = "test credential for authentication"  # noqa: S105


@pytest.fixture
async def auth_client(
    tables: None, database: Database, web_settings: WebSettings
) -> AsyncIterator[httpx.AsyncClient]:
    app: FastAPI = create_app(web_settings)
    provide(app, Resources(web_settings, database, BackgroundWork()))

    @app.get("/test/operator")
    async def operator(user: CurrentOperator) -> UserResponse:
        return user

    async with browser(app) as client:
        yield client


@pytest.fixture
async def accounts(records: Records) -> None:
    hashed = await hash_password(PASSWORD)
    await records.user("passenger", username="passenger", password_hash=hashed)
    await records.user("operator", username="operator", password_hash=hashed)
    await records.user("passenger", username="inactive", password_hash=hashed, is_active=False)


async def sign_in(client: httpx.AsyncClient, username: str) -> str:
    answer = await client.post(
        "/api/v1/auth/login", json={"username": username, "password": PASSWORD}
    )
    assert answer.status_code == 200
    assert answer.headers["cache-control"] == "no-store"
    assert answer.json()["token_type"] == "bearer"  # noqa: S105
    assert answer.json()["expires_in"] == 1800
    return str(answer.json()["access_token"])


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.usefixtures("accounts")
async def test_login_me_and_role_checks(auth_client: httpx.AsyncClient) -> None:
    passenger = await sign_in(auth_client, "passenger")
    operator = await sign_in(auth_client, "operator")

    me = await auth_client.get("/api/v1/auth/me", headers=bearer(passenger))
    assert me.status_code == 200
    assert me.json()["username"] == "passenger"
    assert me.json()["role"] == "passenger"
    assert "password_hash" not in me.json()
    assert (await auth_client.get("/test/operator", headers=bearer(passenger))).status_code == 403
    assert (await auth_client.get("/test/operator", headers=bearer(operator))).status_code == 200
    missing = await auth_client.get("/api/v1/auth/me")
    assert missing.status_code == 401
    assert missing.headers["www-authenticate"] == "Bearer"
    assert (await auth_client.get("/api/v1/auth/me", headers=bearer("invalid"))).status_code == 401


@pytest.mark.usefixtures("accounts")
async def test_logout_revokes_only_that_session_and_is_repeatable(
    auth_client: httpx.AsyncClient,
) -> None:
    first = await sign_in(auth_client, "passenger")
    second = await sign_in(auth_client, "passenger")
    assert first != second

    for _ in range(2):
        assert (
            await auth_client.post("/api/v1/auth/logout", headers=bearer(first))
        ).status_code == 204
    assert (await auth_client.get("/api/v1/auth/me", headers=bearer(first))).status_code == 401
    assert (await auth_client.get("/api/v1/auth/me", headers=bearer(second))).status_code == 200


@pytest.mark.usefixtures("accounts")
async def test_invalid_and_inactive_accounts_get_the_same_answer(
    auth_client: httpx.AsyncClient,
) -> None:
    answers = [
        await auth_client.post("/api/v1/auth/login", json={"username": name, "password": "wrong"})
        for name in ("passenger", "missing", "inactive")
    ]
    assert [answer.status_code for answer in answers] == [401, 401, 401]
    assert {answer.json()["error"]["code"] for answer in answers} == {"invalid_credentials"}
    assert len({answer.json()["error"]["message"] for answer in answers}) == 1
    inactive = await auth_client.post(
        "/api/v1/auth/login", json={"username": "inactive", "password": PASSWORD}
    )
    assert inactive.status_code == 401


@pytest.mark.usefixtures("accounts")
async def test_deactivation_invalidates_existing_tokens(
    auth_client: httpx.AsyncClient, records: Records
) -> None:
    token = await sign_in(auth_client, "passenger")
    await records.owner.execute("UPDATE users SET is_active = false WHERE username = 'passenger'")
    assert (await auth_client.get("/api/v1/auth/me", headers=bearer(token))).status_code == 401


@pytest.mark.usefixtures("accounts")
async def test_role_change_invalidates_existing_tokens(
    auth_client: httpx.AsyncClient, records: Records
) -> None:
    token = await sign_in(auth_client, "passenger")
    await records.owner.execute("UPDATE users SET role = 'operator' WHERE username = 'passenger'")
    assert (await auth_client.get("/api/v1/auth/me", headers=bearer(token))).status_code == 401


@pytest.mark.usefixtures("accounts")
async def test_trip_list_is_scoped_to_the_signed_in_passenger(
    auth_client: httpx.AsyncClient, records: Records
) -> None:
    first = await records.owner.fetchval("SELECT id FROM users WHERE username = 'passenger'")
    second = await records.user(
        "passenger", username="second", password_hash=await hash_password(PASSWORD)
    )
    vehicle = await records.vehicle()
    own_trip = await records.trip(passenger_id=first, vehicle_id=vehicle)
    latest_trip = await records.trip(passenger_id=first, vehicle_id=vehicle, ended_at=FOUND_AT)
    other_trip = await records.trip(
        passenger_id=second, vehicle_id=vehicle, ended_at=FOUND_AT + timedelta(hours=1)
    )

    answer = await auth_client.get(
        "/api/v1/trips",
        headers=bearer(await sign_in(auth_client, "passenger")),
        params={"passenger_id": str(second)},
    )
    assert answer.status_code == 200
    assert [trip["id"] for trip in answer.json()] == [str(latest_trip), str(own_trip)]
    assert answer.headers["cache-control"] == "no-store"
    second_answer = await auth_client.get(
        "/api/v1/trips", headers=bearer(await sign_in(auth_client, "second"))
    )
    assert second_answer.status_code == 200
    assert [trip["id"] for trip in second_answer.json()] == [str(other_trip)]


@pytest.mark.usefixtures("accounts")
async def test_trip_list_requires_a_passenger_account(auth_client: httpx.AsyncClient) -> None:
    assert (await auth_client.get("/api/v1/trips")).status_code == 401
    operator = await sign_in(auth_client, "operator")
    assert (await auth_client.get("/api/v1/trips", headers=bearer(operator))).status_code == 403
    passenger = await sign_in(auth_client, "passenger")
    answer = await auth_client.get("/api/v1/trips", headers=bearer(passenger))
    assert answer.status_code == 200
    assert answer.json() == []


async def test_login_rate_limit_returns_retry_after(
    auth_client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.modules.auth import limits

    monkeypatch.setattr(limits, "ATTEMPTS", 2)
    for _ in range(2):
        assert (
            await auth_client.post(
                "/api/v1/auth/login", json={"username": "missing", "password": "x"}
            )
        ).status_code == 401
    answer = await auth_client.post(
        "/api/v1/auth/login", json={"username": "missing", "password": "x"}
    )
    assert answer.status_code == 429
    assert answer.headers["retry-after"] == "60"
