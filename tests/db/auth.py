"""Sign-in helpers for database-backed API tests."""

import httpx

PASSWORD = "test credential for authentication"  # noqa: S105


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
