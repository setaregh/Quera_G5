"""Bound login attempts per client address in each web process."""

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import ClassVar

from app.core.errors import AppError

ATTEMPTS = 10
WINDOW_SECONDS = 60
MAX_CLIENTS = 4096


class RateLimitedError(AppError):
    status_code = 429
    headers: ClassVar[dict[str, str]] = {"Retry-After": str(WINDOW_SECONDS)}

    def __init__(self) -> None:
        super().__init__("login_rate_limited", "Too many login attempts. Try again later.")


@dataclass
class Window:
    ends_at: float
    attempts: int = 0


class LoginLimiter:
    """A bounded fixed-window limiter. Calls are synchronous on the web event loop."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._clients: dict[str, Window] = {}

    def check(self, client: str) -> None:
        now = self._clock()
        window = self._clients.get(client)
        if window is None or now >= window.ends_at:
            if len(self._clients) >= MAX_CLIENTS:
                self._clients = {
                    key: value for key, value in self._clients.items() if value.ends_at > now
                }
            if client not in self._clients and len(self._clients) >= MAX_CLIENTS:
                raise RateLimitedError()
            window = self._clients[client] = Window(now + WINDOW_SECONDS)
        if window.attempts >= ATTEMPTS:
            raise RateLimitedError()
        window.attempts += 1
