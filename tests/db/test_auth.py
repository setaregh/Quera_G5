"""Authentication through the API and the real web database role."""

import httpx
import pytest
from fastapi import FastAPI

from app.modules.auth.dependencies import CurrentOperator
from app.modules.auth.schemas import UserResponse
from tests.db.auth import PASSWORD, bearer, sign_in
from tests.db.records import Records


@pytest.mark.usefixtures("accounts")
async def test_login_me_and_role_checks(api_app: FastAPI, api_client: httpx.AsyncClient) -> None:
    @api_app.get("/test/operator")
    async def operator_route(user: CurrentOperator) -> UserResponse:
        return user

    passenger = await sign_in(api_client, "passenger")
    operator = await sign_in(api_client, "operator")

    me = await api_client.get("/api/v1/auth/me", headers=bearer(passenger))
    assert me.status_code == 200
    assert me.json()["username"] == "passenger"
    assert me.json()["role"] == "passenger"
    assert "password_hash" not in me.json()
    assert (await api_client.get("/test/operator", headers=bearer(passenger))).status_code == 403
    assert (await api_client.get("/test/operator", headers=bearer(operator))).status_code == 200
    missing = await api_client.get("/api/v1/auth/me")
    assert missing.status_code == 401
    assert missing.headers["www-authenticate"] == "Bearer"
    assert (await api_client.get("/api/v1/auth/me", headers=bearer("invalid"))).status_code == 401


@pytest.mark.usefixtures("accounts")
async def test_logout_revokes_only_that_session_and_is_repeatable(
    api_client: httpx.AsyncClient,
) -> None:
    first = await sign_in(api_client, "passenger")
    second = await sign_in(api_client, "passenger")
    assert first != second

    for _ in range(2):
        assert (
            await api_client.post("/api/v1/auth/logout", headers=bearer(first))
        ).status_code == 204
    assert (await api_client.get("/api/v1/auth/me", headers=bearer(first))).status_code == 401
    assert (await api_client.get("/api/v1/auth/me", headers=bearer(second))).status_code == 200


@pytest.mark.usefixtures("accounts")
async def test_invalid_and_inactive_accounts_get_the_same_answer(
    api_client: httpx.AsyncClient,
) -> None:
    answers = [
        await api_client.post("/api/v1/auth/login", json={"username": name, "password": "wrong"})
        for name in ("passenger", "missing", "inactive")
    ]
    assert [answer.status_code for answer in answers] == [401, 401, 401]
    assert {answer.json()["error"]["code"] for answer in answers} == {"invalid_credentials"}
    assert len({answer.json()["error"]["message"] for answer in answers}) == 1
    inactive = await api_client.post(
        "/api/v1/auth/login", json={"username": "inactive", "password": PASSWORD}
    )
    assert inactive.status_code == 401


@pytest.mark.usefixtures("accounts")
async def test_deactivation_invalidates_existing_tokens(
    api_client: httpx.AsyncClient, records: Records
) -> None:
    token = await sign_in(api_client, "passenger")
    await records.owner.execute("UPDATE users SET is_active = false WHERE username = 'passenger'")
    assert (await api_client.get("/api/v1/auth/me", headers=bearer(token))).status_code == 401


@pytest.mark.usefixtures("accounts")
async def test_role_change_invalidates_existing_tokens(
    api_client: httpx.AsyncClient, records: Records
) -> None:
    token = await sign_in(api_client, "passenger")
    await records.owner.execute("UPDATE users SET role = 'operator' WHERE username = 'passenger'")
    assert (await api_client.get("/api/v1/auth/me", headers=bearer(token))).status_code == 401


async def test_login_rate_limit_returns_retry_after(
    api_client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.modules.auth import limits

    monkeypatch.setattr(limits, "ATTEMPTS", 2)
    for _ in range(2):
        assert (
            await api_client.post(
                "/api/v1/auth/login", json={"username": "missing", "password": "x"}
            )
        ).status_code == 401
    answer = await api_client.post(
        "/api/v1/auth/login", json={"username": "missing", "password": "x"}
    )
    assert answer.status_code == 429
    assert answer.headers["retry-after"] == "60"
