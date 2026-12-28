"""Runs an application the way the web server does, and talks to it like a browser."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

# The web settings that have no default. The values are valid, and used nowhere else.
REQUIRED_SETTINGS = {
    "APP_ENV": "test",
    "DB_PASSWORD": "a-test-database-password",
    "JWT_SECRET": "a-test-signing-secret-of-32-characters",
}


@asynccontextmanager
async def running(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    """Start the application, including its startup checks, and stop it again."""
    async with app.router.lifespan_context(app), browser(app) as client:
        yield client


@asynccontextmanager
async def browser(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    """For an application that needs no database, because it was never started."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
