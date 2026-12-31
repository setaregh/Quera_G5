"""Driver calls through the real API, web role and test database."""

import asyncio
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime

import httpx
import pytest
from fastapi import FastAPI

from app.core.config import WebSettings
from app.core.passwords import hash_password
from app.main import create_app
from app.modules.auth.dependencies import CurrentUser, VerifiedClaims, current_operator
from app.modules.auth.schemas import UserResponse
from tests.db.connections import eventually, until_blocks
from tests.db.records import Records
from tests.db.test_auth import PASSWORD, bearer, sign_in
from tests.web import running

VEHICLES = "/api/v1/vehicles"
REPORTS = "/api/v1/driver-reports"
MARK = "hidden-inscription-92"


@pytest.fixture
def app(web_settings: WebSettings) -> FastAPI:
    return create_app(web_settings)


@pytest.fixture
async def client(records: Records, app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    await records.user(username="staff", password_hash=await hash_password(PASSWORD))
    async with running(app) as browser:
        browser.headers.update(bearer(await sign_in(browser, "staff")))
        yield browser


@pytest.fixture
async def body(records: Records) -> dict[str, str]:
    return {
        "client_report_id": str(uuid.uuid4()),
        "vehicle_id": str(await records.vehicle()),
        "description": "  white case  ",
        "item_type": "earbuds",
        "found_place": " seat ",
        "found_at": "2026-12-30T20:05:00+03:30",
    }


async def counts(records: Records) -> tuple[int, int]:
    return (
        await records.web.fetchval("SELECT count(*) FROM driver_reports"),
        await records.web.fetchval("SELECT count(*) FROM found_items"),
    )


async def test_lookup(client: httpx.AsyncClient, records: Records) -> None:
    plate = "۱۲ک ۳۴۵ ایران ۶۷"
    car = await records.vehicle(plate=plate)
    for query in ("12ك-3", "١٢ک/٣", "۳۴۵", "345 ايران 67"):
        result = await client.get(VEHICLES, params={"query": query})
        assert result.status_code == 200
        assert result.json() == {
            "vehicles": [{"id": str(car), "plate": plate, "color": "white", "model": "Pride"}]
        }
    for query in ("", "1 - ۲", "%%_", "123" + " " * 126):
        assert (await client.get(VEHICLES, params={"query": query})).status_code == 422
    for query in ("999", "12%345", "12_345"):
        assert (await client.get(VEHICLES, params={"query": query})).json() == {"vehicles": []}


async def test_lookup_order(client: httpx.AsyncClient, records: Records) -> None:
    for i in reversed(range(12)):
        await records.vehicle(plate=f"{i:02}123")
    await records.vehicle(plate="۱۲۳")
    for _ in range(2):
        result = await client.get(VEHICLES, params={"query": "123"})
        assert [v["plate"] for v in result.json()["vehicles"]] == [
            "۱۲۳",
            *[f"{i:02}123" for i in range(9)],
        ]


async def test_access(client: httpx.AsyncClient, records: Records, body: dict[str, str]) -> None:
    client.headers.pop("Authorization")
    await records.user("passenger", username="rider", password_hash=await hash_password(PASSWORD))
    for status, headers in [(401, {}), (403, bearer(await sign_in(client, "rider")))]:
        assert (
            await client.get(VEHICLES, params={"query": "123"}, headers=headers)
        ).status_code == status
        assert (await client.post(REPORTS, json=body, headers=headers)).status_code == status
    assert await counts(records) == (0, 0)


@pytest.mark.parametrize("change", ["inactive", "demoted", "revoked", "expired", "different_user"])
@pytest.mark.parametrize("replay", [False, True])
async def test_authorization_changes_after_authentication(
    app: FastAPI,
    client: httpx.AsyncClient,
    records: Records,
    body: dict[str, str],
    change: str,
    *,
    replay: bool,
) -> None:
    body["private_mark"] = MARK
    if replay:
        assert (await client.post(REPORTS, json=body)).status_code == 201
    # A second live session must never authorize a request from the first.
    await sign_in(client, "staff")

    async def change_after_check(user: CurrentUser, claims: VerifiedClaims) -> UserResponse:
        operator = current_operator(user)
        if change == "inactive":
            await records.owner.execute("UPDATE users SET is_active=false WHERE id=$1", user.id)
        elif change == "demoted":
            await records.owner.execute("UPDATE users SET role='passenger' WHERE id=$1", user.id)
        elif change == "revoked":
            await records.web.execute(
                "UPDATE login_sessions SET revoked_at=now() WHERE id=$1", claims.session_id
            )
        elif change == "expired":
            await records.owner.execute(
                """UPDATE login_sessions SET created_at=now()-interval '2 hours',
                   expires_at=now()-interval '1 hour' WHERE id=$1""",
                claims.session_id,
            )
        else:
            await records.owner.execute(
                "UPDATE login_sessions SET user_id=$1 WHERE id=$2",
                await records.user(),
                claims.session_id,
            )
        return operator

    app.dependency_overrides[current_operator] = change_after_check
    result = await client.post(REPORTS, json=body)
    assert result.status_code == 401
    assert result.json()["error"]["code"] == "invalid_session"
    assert "tracking_code" not in result.text
    assert MARK not in result.text
    assert await counts(records) == ((1, 1) if replay else (0, 0))


@pytest.mark.parametrize("change", ["logout", "deactivate"])
async def test_change_during_insert(
    client: httpx.AsyncClient, records: Records, body: dict[str, str], change: str
) -> None:
    async def logout_waits_for_registration() -> bool:
        return bool(
            await records.owner.fetchval(
                """SELECT EXISTS (
                       SELECT FROM pg_locks AS insert_lock
                       JOIN pg_locks AS logout_lock
                         ON insert_lock.pid = ANY(pg_blocking_pids(logout_lock.pid))
                      WHERE NOT insert_lock.granted AND NOT logout_lock.granted
                        AND pg_backend_pid() = ANY(pg_blocking_pids(insert_lock.pid))
                   )"""
            )
        )

    async with asyncio.TaskGroup() as group, records.owner.transaction():
        await records.owner.execute("LOCK TABLE driver_reports IN SHARE MODE")
        registration = group.create_task(client.post(REPORTS, json=body))
        await until_blocks(records.owner, registration)
        if change == "logout":
            logout = group.create_task(client.post("/api/v1/auth/logout"))
            await eventually(logout_waits_for_registration)
        else:
            # Commit the account change before the blocked insert can resume.
            await records.owner.execute("UPDATE users SET is_active=false WHERE username='staff'")
    if change == "logout":
        assert registration.result().status_code == 201
        assert logout.result().status_code == 204
        assert await counts(records) == (1, 1)
    else:
        assert registration.result().status_code == 401
        assert await counts(records) == (0, 0)
    assert (await client.post(REPORTS, json=body)).status_code == 401


async def test_register_and_replay(
    client: httpx.AsyncClient,
    records: Records,
    body: dict[str, str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    body["private_mark"] = f" {MARK} "
    first = await client.post(REPORTS, json=body)
    assert first.status_code == 201
    receipt = first.json()
    assert set(receipt) == {
        "id",
        "tracking_code",
        "client_report_id",
        "original_item_id",
        "created_at",
    }
    assert receipt["tracking_code"].startswith("F-")
    assert receipt["client_report_id"] == body["client_report_id"]
    row = await records.web.fetchrow(
        """SELECT r.item_id, r.original_item_id, r.vehicle_id, u.username, r.description,
                  r.found_place, r.found_at, r.tracking_code, r.item_type
           FROM driver_reports r JOIN users u ON u.id = r.created_by_id WHERE r.id = $1""",
        uuid.UUID(receipt["id"]),
    )
    item = uuid.UUID(receipt["original_item_id"])
    assert row is not None
    assert tuple(row) == (
        item,
        item,
        uuid.UUID(body["vehicle_id"]),
        "staff",
        "white case",
        "seat",
        datetime(2026, 12, 30, 16, 35, tzinfo=UTC),
        receipt["tracking_code"],
        "earbuds",
    )
    assert await records.owner.fetchval("SELECT private_mark FROM driver_reports") == MARK
    body.update(description="white case", found_at="2026-12-30T16:35:00Z", private_mark=MARK)
    retry = await client.post(REPORTS, json=body)
    assert retry.status_code == 201
    assert retry.json() == receipt
    assert await counts(records) == (1, 1)
    await records.merge(item, await records.item())
    merged = await client.post(REPORTS, json=body)
    assert merged.status_code == 201
    assert merged.json() == receipt
    assert await counts(records) == (1, 2)
    for changes in (
        {"description": "different"},
        {"private_mark": None},
        {"private_mark": "different"},
        {"vehicle_id": str(uuid.uuid4())},
        {"found_place": "door"},
        {"item_type": "keys"},
        {"found_at": "2026-12-30T16:36:00Z"},
    ):
        conflict = await client.post(REPORTS, json=body | changes)
        assert conflict.status_code == 409
        assert conflict.json()["error"]["code"] == "client_report_id_conflict"
        assert MARK not in conflict.text
    assert MARK not in first.text + retry.text + merged.text + "".join(capsys.readouterr())


async def test_optional_mark_and_independent_ids(
    client: httpx.AsyncClient, records: Records, body: dict[str, str]
) -> None:
    first = await client.post(REPORTS, json=body)
    assert first.status_code == 201
    for mark in (None, "   "):
        assert (
            await client.post(REPORTS, json={**body, "private_mark": mark})
        ).json() == first.json()
    other = await client.post(
        REPORTS, json={**body, "client_report_id": str(uuid.uuid4()), "private_mark": "  "}
    )
    assert other.status_code == 201
    await records.user(username="second", password_hash=await hash_password(PASSWORD))
    client.headers.update(bearer(await sign_in(client, "second")))
    third = await client.post(REPORTS, json={**body, "private_mark": None})
    assert third.status_code == 201
    assert await counts(records) == (3, 3)
    assert await records.owner.fetchval("SELECT count(private_mark) FROM driver_reports") == 0
    assert len({r.json()["tracking_code"] for r in (first, other, third)}) == 3


async def test_invalid(
    client: httpx.AsyncClient,
    records: Records,
    body: dict[str, str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    body["private_mark"] = MARK
    for key, value in [
        ("item_type", "unknown"),
        ("vehicle_id", "bad"),
        ("client_report_id", "bad"),
        ("found_at", "bad"),
        ("found_at", "2026-12-30T16:35:00"),
        ("description", " "),
        ("found_place", "  "),
        ("private_mark", [MARK]),
        *(
            (field, "forged")
            for field in (
                "created_by_id",
                "session_id",
                "tracking_code",
                "item_id",
                "original_item_id",
                "created_at",
                "updated_at",
                "is_merged",
                "merged_into_id",
                "version",
            )
        ),
    ]:
        result = await client.post(REPORTS, json={**body, key: value})
        assert result.status_code == 422
        assert result.json()["error"]["code"] == "invalid_request"
        assert MARK not in result.text
    missing = await client.post(REPORTS, json={**body, "vehicle_id": str(uuid.uuid4())})
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "vehicle_not_found"
    assert await counts(records) == (0, 0)
    assert MARK not in "".join(capsys.readouterr())


@pytest.mark.parametrize("conflict", [False, True])
async def test_simultaneous_registration(
    client: httpx.AsyncClient,
    records: Records,
    body: dict[str, str],
    capsys: pytest.CaptureFixture[str],
    *,
    conflict: bool,
) -> None:
    async def both_waiting() -> bool:
        return bool(
            await records.owner.fetchval(
                """SELECT count(*) = 2 FROM pg_locks WHERE NOT granted
               AND relation = 'driver_reports'::regclass
               AND pg_backend_pid() = ANY(pg_blocking_pids(pid))"""
            )
        )

    second = {**body, "private_mark": MARK} if conflict else body
    async with asyncio.TaskGroup() as group, records.owner.transaction():
        # Hold both inserts until both requests have already missed the initial lookup.
        await records.owner.execute("LOCK TABLE driver_reports IN SHARE MODE")
        a = group.create_task(client.post(REPORTS, json=body))
        b = group.create_task(client.post(REPORTS, json=second))
        await eventually(both_waiting)
    results = sorted([a.result(), b.result()], key=lambda response: response.status_code)
    assert MARK not in results[0].text + results[1].text + "".join(capsys.readouterr())
    assert results[0].status_code == 201
    if conflict:
        assert results[1].status_code == 409
        assert results[1].json()["error"]["code"] == "client_report_id_conflict"
    else:
        assert results[1].status_code == 201
        assert results[0].json() == results[1].json()
    assert await counts(records) == (1, 1)


async def test_unrelated_failure_rolls_back(
    client: httpx.AsyncClient,
    records: Records,
    body: dict[str, str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Occupy the next code to force a different unique violation during the second flush.
    next_code = await records.owner.fetchval("SELECT nextval('report_code_seq') + 1")
    await records.report(await records.item(), tracking_code=f"F-{next_code}")
    result = await client.post(REPORTS, json={**body, "private_mark": MARK})
    assert result.status_code == 500
    assert result.json()["error"]["code"] == "internal_error"
    assert await counts(records) == (1, 1)
    assert MARK not in result.text + "".join(capsys.readouterr())


async def test_openapi(client: httpx.AsyncClient) -> None:
    paths = (await client.get("/openapi.json")).json()["paths"]
    assert "201" in paths[REPORTS]["post"]["responses"]
    assert "200" in paths[VEHICLES]["get"]["responses"]
