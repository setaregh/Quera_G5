"""The passenger's chat through the API. Only the model is replaced."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from datetime import timedelta

import httpx
import pytest

from app.core.background import BackgroundWork
from app.core.config import WebSettings
from app.core.passwords import hash_password
from app.db.engine import Database
from app.dependencies import Resources, provide
from app.main import create_app
from app.modules.chat import limits, reading, worker
from app.modules.chat.model import MockModel, ModelError, ModelMessage
from tests.db.auth import PASSWORD, bearer, sign_in
from tests.db.connections import eventually
from tests.db.records import Records
from tests.web import browser

PIECES = ("What ", "colour ", "is\n", "it?")


@dataclass
class FakeModel:
    """Sends ``PIECES``. With ``pause_after``, it waits there until ``go_on`` is set."""

    pause_after: int | None = None
    fail_after: int | None = None
    prompts: list[list[ModelMessage]] = field(default_factory=list)
    go_on: asyncio.Event = field(default_factory=asyncio.Event)

    async def stream(self, messages: Sequence[ModelMessage]) -> AsyncIterator[str]:
        self.prompts.append(list(messages))
        for number, piece in enumerate(PIECES):
            if number == self.fail_after:
                raise ModelError("The connection failed")
            if number == self.pause_after:
                await self.go_on.wait()
            yield piece


@dataclass
class Person:
    id: uuid.UUID
    client: httpx.AsyncClient
    headers: dict[str, str]

    async def get(self, path: str, **headers: str) -> httpx.Response:
        return await self.client.get(f"/api/v1{path}", headers={**self.headers, **headers})

    async def post(self, path: str, **body: object) -> httpx.Response:
        return await self.client.post(f"/api/v1{path}", headers=self.headers, json=body)

    async def send(
        self, case: uuid.UUID, text: str = "My bag is gone", message_id: uuid.UUID | None = None
    ) -> httpx.Response:
        return await self.post(
            f"/cases/{case}/messages",
            content=text,
            client_message_id=str(message_id or uuid.uuid4()),
        )


@dataclass
class World:
    passenger: Person
    stranger: Person
    sara: Person
    case: uuid.UUID
    model: FakeModel
    resources: Resources
    records: Records

    async def new_case(self, status: str = "assistant") -> uuid.UUID:
        trip = await self.records.trip(passenger_id=self.passenger.id)
        return await self.records.case(trip_id=trip, status=status)

    async def saved(self, message_id: str) -> tuple[str, str]:
        row = await self.records.web.fetchrow(
            "SELECT content, status FROM messages WHERE id = $1", uuid.UUID(message_id)
        )
        assert row is not None
        return row["content"], row["status"]

    async def until(self, reply: str, content: str) -> None:
        async def is_saved() -> bool:
            return (await self.saved(reply))[0] == content

        await eventually(is_saved)

    async def end_of(self, reply: str) -> tuple[str, str]:
        async def has_ended() -> bool:
            return (await self.saved(reply))[1] != "streaming"

        await eventually(has_ended)
        return await self.saved(reply)

    async def chat(self) -> list[tuple[str, str, str]]:
        answer = await self.passenger.get(f"/cases/{self.case}")
        assert answer.status_code == 200, answer.text
        return [(m["sender_type"], m["content"], m["status"]) for m in answer.json()["messages"]]


@pytest.fixture
async def world(
    records: Records, database: Database, web_settings: WebSettings
) -> AsyncIterator[World]:
    app = create_app(web_settings)
    model = FakeModel()
    resources = Resources(web_settings, database, BackgroundWork(), model)
    provide(app, resources)
    hashed = await hash_password(PASSWORD)
    async with browser(app) as client:

        async def person(role: str, name: str) -> Person:
            user_id = await records.user(role, username=name, password_hash=hashed)
            return Person(user_id, client, bearer(await sign_in(client, name)))

        passenger = await person("passenger", "passenger")
        trip = await records.trip(passenger_id=passenger.id)
        yield World(
            passenger=passenger,
            stranger=await person("passenger", "stranger"),
            sara=await person("operator", "sara"),
            case=await records.case(trip_id=trip, status="assistant"),
            model=model,
            resources=resources,
            records=records,
        )
        await resources.background.stop()


def events(answer: httpx.Response) -> list[tuple[str, dict[str, str]]]:
    assert answer.status_code == 200, answer.text
    assert answer.headers["content-type"].startswith("text/event-stream")
    found = []
    for block in answer.text.split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines() if line[:1] != ":")
        if lines:
            found.append((lines["event"], json.loads(lines["data"])))
    return found


def text_of(answer: httpx.Response) -> str:
    return "".join(data["content"] for name, data in events(answer) if name == "delta")


def code(answer: httpx.Response) -> str:
    return str(answer.json()["error"]["code"])


async def test_message_is_answered_streamed_and_measured(
    world: World, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="app")
    sent = await world.passenger.send(world.case, "  My bag is gone  ")
    assert sent.status_code == 201
    message, reply = sent.json()["message"], sent.json()["reply"]
    assert (message["content"], message["status"]) == ("My bag is gone", "complete")
    assert (reply["content"], reply["status"]) == ("", "streaming")
    assert reply["reply_to_id"] == message["id"]

    stream = await world.passenger.get(f"/cases/{world.case}/replies/{reply['id']}/stream")
    assert text_of(stream) == "".join(PIECES)
    assert events(stream)[-1] == ("done", {"status": "complete"})
    assert [name for name, _ in events(stream)].count("done") == 1
    assert await world.chat() == [
        ("passenger", "My bag is gone", "complete"),
        ("assistant", "".join(PIECES), "complete"),
    ]

    run = await world.records.web.fetchrow("SELECT * FROM model_runs")
    assert run is not None
    assert (run["status"], run["output_tokens"]) == ("succeeded", 6)
    assert run["input_tokens"] > 0
    assert 0 <= run["first_token_ms"] <= run["total_ms"]

    async def is_logged() -> bool:
        return "1 requests in this chat" in caplog.text

    await eventually(is_logged)
    assert "My bag" not in caplog.text


async def test_repeated_message_is_saved_once_and_reaches_the_model_once(world: World) -> None:
    message_id = uuid.uuid4()
    first, again = await asyncio.gather(
        world.passenger.send(world.case, message_id=message_id),
        world.passenger.send(world.case, message_id=message_id),
    )
    assert first.status_code == again.status_code == 201
    assert first.json()["message"] == again.json()["message"]
    assert first.json()["reply"]["id"] == again.json()["reply"]["id"]
    await world.end_of(first.json()["reply"]["id"])
    assert len(world.model.prompts) == 1

    third = await world.passenger.send(world.case)
    await world.end_of(third.json()["reply"]["id"])
    assert len(world.model.prompts) == 2
    questions = [text for sender, text, _ in await world.chat() if sender == "passenger"]
    assert questions == ["My bag is gone"] * 2


async def test_used_id_is_refused_for_another_text_or_case(world: World) -> None:
    message_id = uuid.uuid4()
    await world.passenger.send(world.case, message_id=message_id)
    for answer in (
        await world.passenger.send(world.case, "another text", message_id),
        await world.passenger.send(await world.new_case(), message_id=message_id),
    ):
        assert (answer.status_code, code(answer)) == (409, "duplicate_request")
    assert len(world.model.prompts) <= 1


async def test_nobody_else_can_use_the_chat(world: World) -> None:
    reply = (await world.passenger.send(world.case)).json()["reply"]["id"]
    await world.end_of(reply)
    before = await world.chat()
    paths = ("", f"/replies/{reply}/stream")
    for person, status in ((world.stranger, 404), (world.sara, 403)):
        answers = [await person.get(f"/cases/{world.case}{path}") for path in paths]
        answers += [await person.post(f"/cases/{world.case}/{name}") for name in ("reply", "stop")]
        answers.append(await person.send(world.case))
        assert [answer.status_code for answer in answers] == [status] * 5
        assert not any("bag" in answer.text for answer in answers)
    assert (await world.stranger.get("/cases")).json() == []
    world.passenger.headers.clear()
    assert (await world.passenger.get(f"/cases/{world.case}")).status_code == 401
    world.passenger.headers.update(bearer(await sign_in(world.passenger.client, "passenger")))
    assert await world.chat() == before


async def test_reply_of_one_case_cannot_be_read_through_another(world: World) -> None:
    reply = (await world.passenger.send(world.case)).json()["reply"]["id"]
    other = await world.new_case()
    answer = await world.passenger.get(f"/cases/{other}/replies/{reply}/stream")
    assert (answer.status_code, code(answer)) == (404, "reply_not_found")


async def test_staff_information_reaches_neither_the_passenger_nor_the_model(world: World) -> None:
    note = await world.sara.post(
        f"/support/cases/{world.case}/notes", content="SECRET", client_note_id=str(uuid.uuid4())
    )
    assert note.status_code == 200
    item = await world.records.item()
    await world.records.report(item, private_mark="SECRET blue triangle", description="SECRET")
    sent = await world.passenger.send(world.case)
    await world.end_of(sent.json()["reply"]["id"])
    chat = await world.passenger.get(f"/cases/{world.case}")
    cases = await world.passenger.get("/cases")
    assert "SECRET" not in f"{world.model.prompts}{sent.text}{chat.text}{cases.text}"
    assert [case["id"] for case in cases.json()] == [str(world.case)]


async def test_reply_goes_on_until_an_operator_accepts(world: World) -> None:
    world.model.pause_after = 2
    reply = (await world.passenger.send(world.case)).json()["reply"]["id"]
    following = asyncio.create_task(
        world.passenger.get(f"/cases/{world.case}/replies/{reply}/stream")
    )
    await world.until(reply, "What colour ")

    asked = await world.passenger.post(
        f"/cases/{world.case}/operator-request", client_action_id=str(uuid.uuid4())
    )
    assert asked.json()["status"] == "waiting"
    assert (await world.sara.get(f"/support/cases/{world.case}")).status_code == 200
    assert (await world.saved(reply))[1] == "streaming"

    accepted = await world.sara.post(
        f"/support/cases/{world.case}/accept", client_action_id=str(uuid.uuid4())
    )
    assert accepted.status_code == 200
    world.model.go_on.set()
    stream = await following
    assert events(stream)[-1] == ("done", {"status": "interrupted"})
    assert text_of(stream) == "What colour "
    await asyncio.sleep(3 * worker.SAVE_EVERY_SECONDS)
    assert await world.saved(reply) == ("What colour ", "interrupted")

    later = await world.passenger.send(world.case, "It is blue")
    assert (later.status_code, later.json()["reply"]) == (201, None)
    refused = await world.passenger.post(f"/cases/{world.case}/reply")
    assert (refused.status_code, code(refused)) == (409, "operator_responsible")
    assert len(world.model.prompts) == 1


async def test_new_messages_wait_for_the_operator_without_an_answer(world: World) -> None:
    world.model.pause_after = 2
    reply = (await world.passenger.send(world.case)).json()["reply"]["id"]
    await world.until(reply, "What colour ")
    await world.passenger.post(
        f"/cases/{world.case}/operator-request", client_action_id=str(uuid.uuid4())
    )

    sent = await world.passenger.send(world.case, "It is navy blue")
    assert (sent.status_code, sent.json()["reply"]) == (201, None)
    assert (await world.saved(reply))[1] == "streaming"
    world.model.go_on.set()
    assert await world.end_of(reply) == ("".join(PIECES), "complete")

    refused = await world.passenger.post(f"/cases/{world.case}/reply")
    assert (refused.status_code, code(refused)) == (409, "waiting_for_operator")
    assert len(world.model.prompts) == 1
    seen = await world.sara.get(f"/support/cases/{world.case}")
    assert seen.json()["messages"][-1]["content"] == "It is navy blue"


async def test_passenger_stops_and_tries_again(world: World) -> None:
    world.model.pause_after = 2
    first = (await world.passenger.send(world.case)).json()
    await world.until(first["reply"]["id"], "What colour ")
    for _ in range(2):
        stopped = await world.passenger.post(f"/cases/{world.case}/stop")
        assert stopped.status_code == 200
        assert stopped.json()["messages"][-1]["status"] == "interrupted"
    run = await world.records.web.fetchrow("SELECT end_reason, output_tokens FROM model_runs")
    assert run is not None
    assert tuple(run) == ("passenger_stopped", 3)

    world.model.pause_after = None
    again, twice = await asyncio.gather(
        world.passenger.post(f"/cases/{world.case}/reply"),
        world.passenger.post(f"/cases/{world.case}/reply"),
    )
    assert again.json()["message"] == first["message"]
    assert again.json()["reply"]["id"] == twice.json()["reply"]["id"] != first["reply"]["id"]
    await world.end_of(again.json()["reply"]["id"])
    assert len(world.model.prompts) == 2
    assert world.model.prompts[0] == world.model.prompts[1]
    assert await world.chat() == [
        ("passenger", "My bag is gone", "complete"),
        ("assistant", "What colour ", "interrupted"),
        ("assistant", "".join(PIECES), "complete"),
    ]


@pytest.mark.parametrize("fail_after", [0, 2])
async def test_report_survives_a_failed_model_and_can_be_answered_again(
    world: World, fail_after: int
) -> None:
    world.model.fail_after = fail_after
    reply = (await world.passenger.send(world.case)).json()["reply"]["id"]
    assert await world.end_of(reply) == ("".join(PIECES[:fail_after]), "failed")
    stream = await world.passenger.get(f"/cases/{world.case}/replies/{reply}/stream")
    assert events(stream)[-1] == ("done", {"status": "failed"})

    world.model.fail_after = None
    again = (await world.passenger.post(f"/cases/{world.case}/reply")).json()["reply"]["id"]
    assert await world.end_of(again) == ("".join(PIECES), "complete")


async def test_model_that_hangs_is_given_up(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(reading, "ANSWER_SECONDS", 0.5)
    world.model.pause_after = 1
    reply = (await world.passenger.send(world.case)).json()["reply"]["id"]
    assert await world.end_of(reply) == ("What ", "failed")
    assert await world.records.web.fetchval("SELECT end_reason FROM model_runs") == (
        "provider_timeout"
    )


async def test_silent_model_keeps_its_lease(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(worker, "RENEW_EVERY_SECONDS", 0.1)
    world.model.pause_after = 0
    await world.passenger.send(world.case)
    lease = "SELECT lease_expires_at FROM model_runs"
    first = await world.records.web.fetchval(lease)

    async def was_renewed() -> bool:
        return bool(await world.records.web.fetchval(lease) > first)

    await eventually(was_renewed)


async def test_browser_continues_where_it_lost_the_connection(world: World) -> None:
    reply = (await world.passenger.send(world.case)).json()["reply"]["id"]
    await world.end_of(reply)  # nobody was listening
    path = f"/cases/{world.case}/replies/{reply}/stream"
    whole = await world.passenger.get(path)
    assert f"id: {reply}:{len(''.join(PIECES))}\n" in whole.text
    rest = await world.passenger.get(path, **{"Last-Event-ID": f"{reply}:5"})
    assert text_of(rest) == "".join(PIECES)[5:]
    nothing = await world.passenger.get(path, **{"Last-Event-ID": f"{reply}:99"})
    assert events(nothing) == [("done", {"status": "complete"})]


async def test_newer_question_ends_the_older_reply(world: World) -> None:
    world.model.pause_after = 1
    old = (await world.passenger.send(world.case, "It is black")).json()["reply"]["id"]
    await world.until(old, "What ")
    world.model.pause_after = None
    new = (await world.passenger.send(world.case, "No, blue")).json()["reply"]["id"]
    assert await world.end_of(old) == ("What ", "interrupted")
    assert await world.end_of(new) == ("".join(PIECES), "complete")
    assert [part["content"] for part in world.model.prompts[1][1:]] == ["It is black", "No, blue"]


async def test_new_case_gets_its_first_question(world: World) -> None:
    trip = await world.records.trip(passenger_id=world.passenger.id)
    case = await world.passenger.post(
        "/cases", trip_id=str(trip), item_type="bag", summary="A blue bag"
    )
    answer = await world.passenger.post(f"/cases/{case.json()['id']}/reply")
    assert answer.json()["message"]["content"] == "A blue bag"
    assert (await world.end_of(answer.json()["reply"]["id"]))[1] == "complete"


async def test_closed_case_takes_nothing_new_but_repeats_its_answer(world: World) -> None:
    message_id = uuid.uuid4()
    first = await world.passenger.send(world.case, message_id=message_id)
    await world.end_of(first.json()["reply"]["id"])
    await world.records.owner.execute(
        "UPDATE cases SET status = 'closed', close_outcome = 'not_delivered', "
        "close_reason = 'Not found', closed_at = now() WHERE id = $1",
        world.case,
    )
    for answer in (
        await world.passenger.send(world.case),
        await world.passenger.post(f"/cases/{world.case}/reply"),
    ):
        assert (answer.status_code, code(answer)) == (409, "case_closed")
    again = await world.passenger.send(world.case, message_id=message_id)
    assert again.status_code == 201
    assert again.json()["message"] == first.json()["message"]


async def test_stopping_the_server_marks_the_reply_as_interrupted(world: World) -> None:
    world.model.pause_after = 2
    reply = (await world.passenger.send(world.case)).json()["reply"]["id"]
    await world.until(reply, "What colour ")
    await world.resources.background.stop()
    assert await world.saved(reply) == ("What colour ", "interrupted")
    assert await world.records.web.fetchval("SELECT end_reason FROM model_runs") == "shutdown"


async def test_panel_works_while_four_chats_are_answered(
    world: World, database: Database, web_settings: WebSettings
) -> None:
    provide_model = Resources(
        web_settings, database, world.resources.background, MockModel(seconds_per_piece=0.5)
    )
    app = create_app(web_settings)
    provide(app, provide_model)
    async with browser(app) as client:
        world.passenger.client = world.sara.client = client
        chats = [await world.new_case() for _ in range(4)]
        sent = await asyncio.gather(
            *(
                world.passenger.send(case, f"lost item number {number}")
                for number, case in enumerate(chats)
            )
        )
        replies = [answer.json()["reply"]["id"] for answer in sent]

        async def all_started() -> bool:
            return all([(await world.saved(reply))[0] for reply in replies])

        await eventually(all_started)
        assert (await world.sara.get(f"/support/cases/{world.case}")).status_code == 200
        note_id = str(uuid.uuid4())
        for _ in range(2):
            note = await world.sara.post(
                f"/support/cases/{world.case}/notes", content="On hold", client_note_id=note_id
            )
            assert note.status_code == 200
        assert [(await world.saved(reply))[1] for reply in replies] == ["streaming"] * 4

        opened = await world.sara.get(f"/support/cases/{world.case}")
        assert [note["content"] for note in opened.json()["notes"]] == ["On hold"]
        for number, (case, reply) in enumerate(zip(chats, replies, strict=True)):
            assert (await world.end_of(reply))[1] == "complete"
            chat = (await world.passenger.get(f"/cases/{case}")).json()["messages"]
            assert [message["id"] for message in chat][1:] == [reply]
            assert chat[0]["content"] == f"lost item number {number}"


@pytest.mark.parametrize("content", ["", "  \n ", "x" * 4001, "a\x00b"])
async def test_unusable_text_is_refused(world: World, content: str) -> None:
    answer = await world.passenger.send(world.case, content)
    assert (answer.status_code, code(answer)) == (422, "invalid_request")
    assert world.model.prompts == []


async def test_cases_come_in_pages_and_per_trip(world: World) -> None:
    trip = await world.records.trip(passenger_id=world.passenger.id)
    for _ in range(5):
        await world.records.case(trip_id=trip, status="assistant")

    async def ids(query: str) -> list[str]:
        answer = await world.passenger.get(f"/cases?{query}")
        assert answer.status_code == 200, answer.text
        return [case["id"] for case in answer.json()]

    everything = await ids("")
    assert len(everything) == 6
    assert await ids("limit=4") == everything[:4]
    assert await ids("limit=4&offset=4") == everything[4:]
    of_trip = await ids(f"trip_id={trip}")
    assert sorted(of_trip) == sorted(set(everything) - {str(world.case)})
    assert await ids(f"trip_id={trip}&limit=4&offset=4") == of_trip[4:]
    assert (await world.stranger.get(f"/cases?trip_id={trip}")).json() == []
    for query in ("limit=0", "limit=101", "offset=-1", "trip_id=x"):
        assert (await world.passenger.get(f"/cases?{query}")).status_code == 422


async def test_assistant_answers_a_limited_number_of_messages(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(limits, "ANSWERS", 2)
    other = await world.new_case()
    first_id = uuid.uuid4()
    first = await world.passenger.send(world.case, message_id=first_id)
    assert (await world.passenger.send(other)).status_code == 201

    refused = await world.passenger.send(world.case, "One more")
    assert refused.status_code == 429
    assert refused.json()["error"]["code"] == "too_many_answers"
    assert refused.headers["retry-after"] == "60"
    assert "One more" not in [content for _, content, _ in await world.chat()]

    again = await world.passenger.send(world.case, message_id=first_id)
    assert again.status_code == 201
    assert again.json()["message"]["id"] == first.json()["message"]["id"]
    with_operator = await world.records.case(
        trip_id=await world.records.trip(passenger_id=world.passenger.id),
        assigned_operator_id=world.sara.id,
    )
    assert (await world.passenger.send(with_operator)).status_code == 201

    monkeypatch.setattr(limits, "WINDOW", timedelta(0))
    assert (await world.passenger.send(world.case, "One more")).status_code == 201


async def test_limit_of_one_passenger_does_not_stop_another(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(limits, "ANSWERS", 1)
    assert (await world.passenger.send(world.case)).status_code == 201
    assert (await world.passenger.send(world.case)).status_code == 429
    strangers_trip = await world.records.trip(passenger_id=world.stranger.id)
    strangers = await world.records.case(trip_id=strangers_trip, status="assistant")
    assert (await world.stranger.send(strangers)).status_code == 201
