"""Background work gets time to clean up, and never disappears without a trace."""

from __future__ import annotations

import asyncio
import gc
import logging

import pytest

from app.core.background import BackgroundWork
from app.core.errors import UnavailableError
from app.core.logging import TextFormatter
from app.core.request_context import current_request_id


async def test_stop_lets_a_task_save_its_last_state() -> None:
    background = BackgroundWork()
    steps: list[str] = []

    async def reply() -> None:
        steps.append("started")
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            await asyncio.sleep(0.01)
            steps.append("saved")
            raise

    task = background.start(reply(), "reply")
    await asyncio.sleep(0)
    await background.stop()

    assert steps == ["started", "saved"]
    assert task.cancelled()


async def test_task_that_does_not_stop_cannot_hold_up_the_shutdown(
    caplog: pytest.LogCaptureFixture,
) -> None:
    background = BackgroundWork(stop_seconds=0.05)
    release = asyncio.Event()

    async def stubborn() -> None:
        while not release.is_set():
            try:
                await release.wait()
            except asyncio.CancelledError:
                continue

    task = background.start(stubborn(), "reply 42")
    await asyncio.sleep(0)
    try:
        async with asyncio.timeout(1):
            await background.stop()
    finally:  # otherwise a failure here would leave a task that nothing can end
        release.set()
        await asyncio.wait({task})

    assert "did not stop in time: reply 42" in caplog.text


async def test_no_new_work_while_stopping() -> None:
    background = BackgroundWork()
    await background.stop()

    async def work() -> None: ...

    with pytest.raises(UnavailableError) as caught:
        background.start(work(), "late")

    assert caught.value.code == "shutting_down"


async def test_failure_is_logged_with_the_request_that_started_it(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.handler.setFormatter(TextFormatter("%(message)s%(suffix)s"))
    background = BackgroundWork()

    async def fail() -> None:
        raise RuntimeError("a bug")

    token = current_request_id.set("request-7")
    task = background.start(fail(), "reply 42")
    current_request_id.reset(token)
    await asyncio.wait({task})
    await asyncio.sleep(0)

    (record,) = [record for record in caplog.records if record.levelno == logging.ERROR]
    assert record.exc_info
    assert "Background work failed: reply 42 [request-7]" in caplog.text


async def test_running_task_is_not_garbage_collected() -> None:
    background = BackgroundWork()
    ended: list[str] = []

    async def work() -> None:
        try:
            await asyncio.get_running_loop().create_future()  # nothing else refers to this task
        finally:
            ended.append("ended")

    background.start(work(), "reply")
    await asyncio.sleep(0)
    gc.collect()

    assert ended == []
    await background.stop()
    assert ended == ["ended"]


def test_each_process_has_its_own_worker_id() -> None:
    assert BackgroundWork().worker_id != BackgroundWork().worker_id
