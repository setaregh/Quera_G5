"""Saved messages never change, and a repeated request never adds a second one."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

import pytest

from tests.db.records import Records, race, refused_by

if TYPE_CHECKING:
    from tests.db.conftest import Connect

IMMUTABLE = "tr_messages_final_is_immutable"
ONLY_GROWS = "tr_messages_text_only_grows"
FINAL_STATUSES = ["complete", "interrupted", "failed"]


# What may change


@pytest.mark.parametrize("sender_type", ["passenger", "operator", "system"])
@pytest.mark.parametrize("change", [{"content": "Something else"}, {"status": "streaming"}])
async def test_saved_message_never_changes(
    records: Records, sender_type: str, change: dict[str, object]
) -> None:
    message = await records.message(await records.case(), sender_type=sender_type)

    with refused_by(IMMUTABLE):
        await records.set("messages", message, **change)


async def test_not_even_the_table_owner_changes_a_saved_message(records: Records) -> None:
    message = await records.message(await records.case())

    with refused_by(IMMUTABLE):
        await records.owner.execute(
            "UPDATE messages SET content = 'Something else' WHERE id = $1", message
        )


async def test_streaming_reply_grows_and_then_ends(records: Records) -> None:
    reply = await records.reply(await records.case())

    await records.set("messages", reply, content="What")
    await records.set("messages", reply, content="What colour is it?", status="complete")

    assert await records.value("messages", "content", reply) == "What colour is it?"


@pytest.mark.parametrize("new_text", ["", "Wha", "Which", "what colour"])
async def test_streaming_text_is_never_rewritten(records: Records, new_text: str) -> None:
    """A browser resumes from a position in the text, so earlier text must stay as it was."""
    reply = await records.reply(await records.case(), content="What")

    with refused_by(ONLY_GROWS):
        await records.set("messages", reply, content=new_text)


@pytest.mark.parametrize("final", FINAL_STATUSES)
@pytest.mark.parametrize("new_status", ["streaming", *FINAL_STATUSES])
async def test_ended_reply_is_final(records: Records, final: str, new_status: str) -> None:
    reply = await records.reply(await records.case())
    await records.set("messages", reply, status=final)

    with refused_by(IMMUTABLE):
        await records.set("messages", reply, status=new_status)


@pytest.mark.parametrize("status", FINAL_STATUSES)
async def test_reply_cannot_appear_already_ended(records: Records, status: str) -> None:
    case = await records.case()

    with refused_by("tr_messages_reply_starts_streaming"):
        await records.reply(case, status=status)


async def test_late_answer_cannot_replace_an_interrupted_one(
    records: Records, connect: Connect
) -> None:
    """An operator accepts the case while the last piece of the answer is being saved."""
    reply = await records.reply(await records.case(), content="Partial")

    with refused_by(IMMUTABLE):
        await race(
            records.web,
            await connect("app_user"),
            lambda connection: connection.execute(
                "UPDATE messages SET status = 'interrupted' WHERE id = $1", reply
            ),
            lambda connection: connection.execute(
                "UPDATE messages SET content = 'Partial and more', status = 'complete' "
                "WHERE id = $1",
                reply,
            ),
        )

    assert await records.value("messages", "content", reply) == "Partial"


async def test_reader_sees_only_committed_text(records: Records, connect: Connect) -> None:
    reply = await records.reply(await records.case(), content="Saved")
    reader = await connect("app_user")
    read = "SELECT content FROM messages WHERE id = $1"

    async with records.web.transaction():
        await records.set("messages", reply, content="Saved and more")
        assert await reader.fetchval(read, reply) == "Saved"

    assert await reader.fetchval(read, reply) == "Saved and more"


async def test_database_and_python_count_characters_alike(records: Records) -> None:
    """The resume position is a number of characters, so both sides must agree on it."""
    text = "سلام 👋 نیم‌فاصله 👨‍👩‍👧"
    message = await records.message(await records.case(), content=text)

    assert await records.value("messages", "char_length(content)", message) == len(text)


# Repeated requests


async def test_repeated_message_is_saved_once(records: Records) -> None:
    case, sender, request = await records.case(), await records.user("passenger"), uuid.uuid4()
    await records.message(case, sender_id=sender, client_message_id=request)

    with refused_by("uq_messages_client_id"):
        await records.message(case, sender_id=sender, client_message_id=request)

    await records.message(case, sender_id=sender, client_message_id=uuid.uuid4())


async def test_same_message_sent_twice_at_once_is_saved_once(
    records: Records, connect: Connect
) -> None:
    case, sender, request = await records.case(), await records.user("passenger"), uuid.uuid4()

    with refused_by("uq_messages_client_id"):
        await race(
            records.web,
            await connect("app_user"),
            lambda connection: records.message(
                case, connection, sender_id=sender, client_message_id=request
            ),
            lambda connection: records.message(
                case, connection, sender_id=sender, client_message_id=request
            ),
        )

    assert await records.web.fetchval("SELECT count(*) FROM messages") == 1


@pytest.mark.parametrize("status", ["streaming", "complete"])
async def test_question_has_one_live_reply(records: Records, status: str) -> None:
    case = await records.case()
    question = await records.message(case)
    reply = await records.reply(case, question)
    await records.set("messages", reply, status=status)

    with refused_by("uq_messages_one_live_reply"):
        await records.reply(case, question)


@pytest.mark.parametrize("status", ["interrupted", "failed"])
async def test_question_can_be_tried_again_after_a_failed_reply(
    records: Records, status: str
) -> None:
    case = await records.case()
    question = await records.message(case)
    await records.set("messages", await records.reply(case, question), status=status)

    await records.reply(case, question)


async def test_position_in_the_chat_is_used_once(records: Records) -> None:
    case = await records.case()
    await records.message(case, seq=1)

    with refused_by("uq_messages_case_seq"):
        await records.message(case, seq=1)

    await records.message(await records.case(), seq=1)


async def test_repeated_note_is_saved_once(records: Records) -> None:
    note = {
        "case_id": await records.case(),
        "author_id": await records.user(),
        "client_note_id": uuid.uuid4(),
        "content": "Called the driver",
    }
    await records.insert("internal_notes", note)

    with refused_by("uq_internal_notes_client_id"):
        await records.insert("internal_notes", note)


# What a message must look like


@pytest.mark.parametrize(
    ("rule", "changes"),
    [
        ("ck_messages_sender_type", {"sender_type": "robot"}),
        ("ck_messages_status", {"sender_type": "system", "status": "streaming"}),
        ("ck_messages_human", {"client_message_id": None}),
        ("ck_messages_reply", {"sender_type": "assistant", "status": "streaming"}),
    ],
)
async def test_message_must_be_consistent(
    records: Records, rule: str, changes: dict[str, object]
) -> None:
    case = await records.case()

    with refused_by(rule):
        await records.message(case, **changes)


async def test_reply_stays_in_its_own_case(records: Records) -> None:
    question = await records.message(await records.case())
    other_case = await records.case()

    with refused_by("fk_messages_reply_same_case"):
        await records.reply(other_case, question)


async def test_summary_describes_its_own_case(records: Records) -> None:
    message = await records.message(await records.case())
    other_case = await records.case()

    with refused_by("fk_summaries_message_same_case"):
        await records.summary(other_case, last_message_id=message)


@pytest.mark.parametrize(
    ("rule", "changes"),
    [
        ("ck_summaries_status", {"status": "lost"}),
        ("ck_summaries_text", {"status": "draft"}),
        ("ck_summaries_review", {"status": "approved"}),
    ],
)
async def test_summary_must_be_complete(
    records: Records, rule: str, changes: dict[str, object]
) -> None:
    case = await records.case()
    if rule != "ck_summaries_text":
        changes |= {"item_details": "Case", "open_points": "Colour", "next_question": "Colour?"}

    with refused_by(rule):
        await records.summary(case, **changes)
