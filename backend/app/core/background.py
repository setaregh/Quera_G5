"""Work that continues after its request was answered, such as writing an AI reply."""

import asyncio
import logging
import uuid
from collections.abc import Coroutine
from typing import Annotated, Any, cast

from fastapi import Depends, Request

from app.core.errors import UnavailableError

logger = logging.getLogger(__name__)

STOP_SECONDS = 5


class BackgroundWork:
    """Runs tasks in this process, and stops them before the database closes.

    At shutdown every task receives ``asyncio.CancelledError``. It can catch it to save its last
    state, and must then raise it again. What it saves must be short, because all tasks together
    have ``stop_seconds``.
    """

    def __init__(self, stop_seconds: float = STOP_SECONDS) -> None:
        # Marks this process as the owner of the AI runs it starts
        self.worker_id = uuid.uuid4()
        self._stop_seconds = stop_seconds
        self._stopping = False
        # asyncio itself keeps only weak references, so a task could vanish while it runs.
        self._tasks: set[asyncio.Task[None]] = set()

    def start(self, work: Coroutine[Any, Any, None], name: str) -> asyncio.Task[None]:
        """Run ``work`` now. The name appears in the log, so use IDs and no personal data."""
        if self._stopping:
            work.close()
            raise UnavailableError("shutting_down", "The server is restarting. Try again.")
        task = asyncio.create_task(work, name=name)
        self._tasks.add(task)
        task.add_done_callback(self._finished)
        return task

    async def stop(self) -> None:
        """Cancel everything, and wait until each task has cleaned up or the time is over."""
        self._stopping = True
        if not self._tasks:
            return
        tasks = set(self._tasks)
        for task in tasks:
            task.cancel()
        _, unfinished = await asyncio.wait(tasks, timeout=self._stop_seconds)
        for task in unfinished:
            logger.error("Background work did not stop in time: %s", task.get_name())

    def _finished(self, task: asyncio.Task[None]) -> None:
        self._tasks.discard(task)
        if not task.cancelled() and (error := task.exception()) is not None:
            logger.error("Background work failed: %s", task.get_name(), exc_info=error)


def get_background(request: Request) -> BackgroundWork:
    return cast("BackgroundWork", request.app.state.background)


BackgroundDep = Annotated[BackgroundWork, Depends(get_background)]
