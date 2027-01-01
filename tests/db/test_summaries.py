"""Summaries in the support panel, through the API. Only the model is replaced."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from app.core.background import BackgroundWork
from app.core.config import WebSettings
from app.db.engine import Database
from app.dependencies import Resources, provide
from app.main import create_app
from app.modules.chat.model import ModelError, ModelMessage
from app.modules.summaries import limits, worker
from tests.db.auth import bearer, sign_in
from tests.db.connections import eventually
from tests.db.records import Records
from tests.web import browser

ANSWER = "1. کیس مشکی\n2. رنگ بند\n3. زیرش چیست؟"
WRITTEN = {"item_details": "کیس مشکی", "open_points": "رنگ بند", "next_question": "زیرش چیست؟"}
EDITED = {"item_details": "کیس سرمه‌ای", "open_points": "", "next_question": "بندش چه رنگی است؟"}


@dataclass
class FakeModel:
    answer: str = ANSWER
    fails: bool = False
    prompts: list[list[ModelMessage]] = field(default_factory=list)
    may_answer: asyncio.Event = field(default_factory=asyncio.Event)

    async def stream(self, messages: Sequence[ModelMessage]) -> AsyncIterator[str]:
        self.prompts.append(list(messages))
        await self.may_answer.wait()
        if self.fails:
            raise ModelError("The connection failed")
        yield self.answer


@dataclass
class Panel:
    client: httpx.AsyncClient
    headers: dict[str, str]
    case: uuid.UUID
    passenger_id: uuid.UUID
    passenger: dict[str, str]
    model: FakeModel
    resources: Resources
    records: Records

    async def write(self, text: str) -> uuid.UUID:
        """A message from the passenger, in a case that an operator already has."""
        answer = await self.client.post(
            f"/api/v1/cases/{self.case}/messages",
            headers=self.passenger,
            json={"content": text, "client_message_id": str(uuid.uuid4())},
        )
        assert answer.status_code == 201, answer.text
        return uuid.UUID(answer.json()["message"]["id"])

    async def post(self, path: str, body: object = None) -> httpx.Response:
        return await self.client.post(
            f"/api/v1/support/cases/{self.case}/{path}", headers=self.headers, json=body
        )

    async def newest(self) -> Any:  # noqa: ANN401  JSON
        answer = await self.client.get(
            f"/api/v1/support/cases/{self.case}/summary", headers=self.headers
        )
        assert answer.status_code == 200, answer.text
        return answer.json()

    async def ready(self) -> Any:  # noqa: ANN401  JSON
        self.model.may_answer.set()

        async def is_ready() -> bool:
            return bool((await self.newest())["status"] != "generating")

        await eventually(is_ready)
        return await self.newest()

    async def draft(self) -> str:
        assert (await self.post("summaries")).status_code == 200
        return str((await self.ready())["id"])


@pytest.fixture
def model() -> FakeModel:
    return FakeModel()


@pytest.fixture
def app(tables: None, database: Database, web_settings: WebSettings, model: FakeModel) -> FastAPI:
    app = create_app(web_settings)
    provide(app, Resources(web_settings, database, BackgroundWork(), summary_model=model))
    return app


@pytest.fixture
async def panel(
    app: FastAPI, accounts: None, records: Records, model: FakeModel
) -> AsyncIterator[Panel]:
    ids = {
        name: await records.web.fetchval("SELECT id FROM users WHERE username = $1", name)
        for name in ("passenger", "operator")
    }
    trip = await records.trip(passenger_id=ids["passenger"])
    async with browser(app) as client:
        yield Panel(
            client=client,
            headers=bearer(await sign_in(client, "operator")),
            case=await records.case(trip_id=trip, assigned_operator_id=ids["operator"]),
            passenger_id=ids["passenger"],
            passenger=bearer(await sign_in(client, "passenger")),
            model=model,
            resources=app.state.resources,
            records=records,
        )
        await app.state.resources.background.stop()


def refused(answer: httpx.Response, status: int, code: str) -> None:
    assert (answer.status_code, answer.json()["error"]["code"]) == (status, code)


async def test_summary_is_written_and_approved_as_edited(panel: Panel) -> None:
    assert await panel.newest() is None
    last = await panel.write("کیس مشکی")
    started = (await panel.post("summaries")).json()
    assert started["status"] == "generating"
    assert started["item_details"] is None

    draft = await panel.ready()
    assert draft["id"] == started["id"]
    assert (draft["status"], draft["last_message_id"]) == ("draft", str(last))
    assert {part: draft[part] for part in WRITTEN} == WRITTEN
    run = await panel.records.web.fetchrow("SELECT * FROM model_runs")
    assert run is not None
    assert (run["status"], run["summary_id"]) == ("succeeded", uuid.UUID(draft["id"]))
    assert 0 < run["input_tokens"] <= 180

    for _ in range(2):
        approved = await panel.post(f"summaries/{draft['id']}/approve", EDITED)
        assert approved.status_code == 200
    saved = await panel.newest()
    assert saved == approved.json()
    assert (saved["status"], saved["reviewed_by"]["full_name"]) == ("approved", "user2")
    assert {part: saved[part] for part in EDITED} == EDITED
    refused(
        await panel.post(f"summaries/{draft['id']}/approve", WRITTEN), 409, "summary_not_a_draft"
    )
    refused(await panel.post(f"summaries/{draft['id']}/reject"), 409, "summary_not_a_draft")


async def test_message_during_the_summary_makes_it_outdated(panel: Panel) -> None:
    await panel.write("کیس مشکی با بند پارچه‌ای")
    await panel.post("summaries")
    await panel.write("رنگش را اشتباه گفتم، سرمه‌ای است")
    old = await panel.ready()
    assert (old["status"], old["is_outdated"]) == ("draft", True)
    refused(await panel.post(f"summaries/{old['id']}/approve", WRITTEN), 409, "summary_outdated")

    new_id = await panel.draft()
    new = await panel.newest()
    assert (new["id"], new["is_outdated"]) == (new_id, False)
    assert new_id != old["id"]
    second_input = panel.model.prompts[1][1]["content"]
    assert "بند پارچه‌ای" in second_input
    assert "سرمه‌ای" in second_input


async def test_late_answer_never_replaces_the_next_summary(panel: Panel) -> None:
    await panel.write("کیس مشکی")
    first = (await panel.post("summaries")).json()["id"]
    await panel.write("نه، سرمه‌ای")
    second = (await panel.post("summaries")).json()["id"]
    assert first != second
    assert (await panel.ready())["id"] == second
    row = await panel.records.web.fetchrow(
        "SELECT status, item_details FROM summaries WHERE id = $1", uuid.UUID(first)
    )
    assert row is not None
    assert tuple(row) == ("failed", None)


async def test_two_clicks_start_one_summary(panel: Panel) -> None:
    await panel.write("کیس مشکی")
    first, second = await asyncio.gather(panel.post("summaries"), panel.post("summaries"))
    assert first.json()["id"] == second.json()["id"]
    await panel.ready()
    assert len(panel.model.prompts) == 1


async def test_model_sees_neither_notes_nor_driver_reports(panel: Panel) -> None:
    await panel.write("کیس مشکی")
    note = {"content": "SECRET", "client_note_id": str(uuid.uuid4())}
    assert (await panel.post("notes", note)).status_code == 200
    await panel.records.report(
        await panel.records.item(), private_mark="SECRET", description="SECRET"
    )
    await panel.draft()
    assert "SECRET" not in str(panel.model.prompts)


@pytest.mark.parametrize("answer", [None, "فقط یک خط"])
async def test_failed_summary_leaves_the_case_usable(panel: Panel, answer: str | None) -> None:
    await panel.write("کیس مشکی")
    panel.model.fails = answer is None
    panel.model.answer = answer or ""
    await panel.post("summaries")
    failed = await panel.ready()
    assert (failed["status"], failed["item_details"]) == ("failed", None)
    refused(
        await panel.post(f"summaries/{failed['id']}/approve", WRITTEN), 409, "summary_not_a_draft"
    )
    panel.model.fails, panel.model.answer = False, ANSWER
    assert await panel.draft() != failed["id"]


async def test_slow_summary_keeps_its_lease(panel: Panel, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(worker, "RENEW_EVERY_SECONDS", 0.05)
    await panel.write("کیس مشکی")
    await panel.post("summaries")
    lease = "SELECT lease_expires_at FROM model_runs"
    first = await panel.records.web.fetchval(lease)

    async def was_renewed() -> bool:
        return bool(await panel.records.web.fetchval(lease) > first)

    await eventually(was_renewed)


async def test_stopping_the_server_ends_the_summary(panel: Panel) -> None:
    await panel.write("کیس مشکی")
    await panel.post("summaries")
    await asyncio.sleep(0.05)
    await panel.resources.background.stop()
    assert (await panel.newest())["status"] == "failed"
    assert await panel.records.web.fetchval("SELECT end_reason FROM model_runs") == "shutdown"


async def test_rejected_summary_stays_rejected(panel: Panel) -> None:
    await panel.write("کیس مشکی")
    draft = await panel.draft()
    for _ in range(2):
        assert (await panel.post(f"summaries/{draft}/reject")).json()["status"] == "rejected"
    refused(await panel.post(f"summaries/{draft}/approve", WRITTEN), 409, "summary_not_a_draft")


async def test_passenger_never_sees_a_summary(panel: Panel) -> None:
    await panel.write("کیس مشکی")
    draft = await panel.draft()
    chat = await panel.client.get(f"/api/v1/cases/{panel.case}", headers=panel.passenger)
    assert WRITTEN["open_points"] not in chat.text
    panel.headers = panel.passenger
    for path, body in (
        ("summaries", None),
        (f"summaries/{draft}/approve", WRITTEN),
        (f"summaries/{draft}/reject", None),
    ):
        refused(await panel.post(path, body), 403, "operator_required")
    answer = await panel.client.get(
        f"/api/v1/support/cases/{panel.case}/summary", headers=panel.passenger
    )
    refused(answer, 403, "operator_required")


async def test_summary_needs_an_open_case_with_a_message(panel: Panel) -> None:
    refused(await panel.post("summaries"), 409, "nothing_to_summarize")
    await panel.write("کیس مشکی")
    draft = await panel.draft()
    own_case, panel.case = panel.case, await panel.records.case()
    refused(await panel.post(f"summaries/{draft}/approve", WRITTEN), 404, "summary_not_found")
    panel.case = uuid.uuid4()
    refused(await panel.post("summaries"), 404, "case_not_found")

    panel.case = own_case
    closing = {"reason": "Not found", "client_action_id": str(uuid.uuid4())}
    assert (await panel.post("close", closing)).status_code == 200
    refused(await panel.post("summaries"), 409, "case_closed")
    refused(await panel.post(f"summaries/{draft}/approve", WRITTEN), 409, "case_closed")
    assert (await panel.newest())["id"] == draft


async def test_approved_summary_stays_visible_behind_a_newer_one(panel: Panel) -> None:
    await panel.write("کیس مشکی")
    first = await panel.draft()
    assert (await panel.newest())["last_approved"] is None
    approved = (await panel.post(f"summaries/{first}/approve", EDITED)).json()
    assert approved["last_approved"] is None

    panel.model.fails = True
    await panel.write("یک برچسب هم دارد")
    await panel.draft()
    failed = await panel.newest()
    assert failed["status"] == "failed"
    assert failed["last_approved"]["id"] == first
    assert failed["last_approved"]["is_outdated"] is True
    assert {name: failed["last_approved"][name] for name in EDITED} == EDITED

    panel.model.fails = False
    second = await panel.draft()
    rejected = (await panel.post(f"summaries/{second}/reject")).json()
    assert (rejected["status"], rejected["last_approved"]["id"]) == ("rejected", first)


async def test_summaries_of_one_case_are_limited(
    panel: Panel, monkeypatch: pytest.MonkeyPatch
) -> None:
    await panel.write("کیس مشکی")
    monkeypatch.setattr(limits, "SUMMARIES", 2)
    await panel.draft()
    panel.model.may_answer.clear()
    writing = (await panel.post("summaries")).json()["id"]
    assert (await panel.post("summaries")).json()["id"] == writing

    await panel.write("یک برچسب هم دارد")
    refused = await panel.post("summaries")
    assert refused.status_code == 429
    assert refused.json()["error"]["code"] == "too_many_summaries"
    assert refused.headers["retry-after"] == "60"
    assert (await panel.ready())["id"] == writing
    assert len(panel.model.prompts) == 2

    monkeypatch.setattr(limits, "WINDOW", timedelta(0))
    assert (await panel.post("summaries")).status_code == 200


async def test_limit_of_one_case_does_not_stop_another(
    panel: Panel, monkeypatch: pytest.MonkeyPatch
) -> None:
    await panel.write("کیس مشکی")
    monkeypatch.setattr(limits, "SUMMARIES", 1)
    await panel.draft()
    assert (await panel.post("summaries")).status_code == 429
    trip = await panel.records.trip(passenger_id=panel.passenger_id)
    panel.case = await panel.records.case(trip_id=trip, status="assistant")
    await panel.write("کلیدم گم شده")
    assert (await panel.post("summaries")).status_code == 200
