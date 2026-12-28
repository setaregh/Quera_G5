"""The two connection pools of one web process."""

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import WebSettings

REQUEST_POOL_SIZE = 5
REQUEST_POOL_OVERFLOW = 3
REQUEST_POOL_WAIT_SECONDS = 5

BACKGROUND_POOL_SIZE = 2
BACKGROUND_POOL_WAIT_SECONDS = 3

# Changing a pool changes this, and the limit of the app_user role must still cover it.
CONNECTIONS_PER_WORKER = REQUEST_POOL_SIZE + REQUEST_POOL_OVERFLOW + BACKGROUND_POOL_SIZE


@dataclass(frozen=True)
class Database:
    """Sessions for web requests, and separate ones for background work.

    AI replies renew a lease every few seconds. With their own connections, a rush of requests
    cannot delay that and cost a reply its lease.
    """

    request_engine: AsyncEngine
    background_engine: AsyncEngine
    request_sessions: async_sessionmaker[AsyncSession]
    background_sessions: async_sessionmaker[AsyncSession]

    async def close(self) -> None:
        await self.request_engine.dispose()
        await self.background_engine.dispose()


def create_database(settings: WebSettings) -> Database:
    """Create the pools. No connection is opened until one is needed."""

    def engine(size: int, overflow: int, wait: float, name: str) -> AsyncEngine:
        return create_async_engine(
            settings.database_url(),
            pool_size=size,
            max_overflow=overflow,
            pool_timeout=wait,
            pool_pre_ping=True,
            pool_recycle=1800,
            hide_parameters=True,
            connect_args={
                "timeout": 5,
                "ssl": settings.db_ssl.value,
                "server_settings": {"application_name": f"lost-items {name}"},
            },
        )

    def sessions(for_engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
        # Without autobegin, a query outside "async with session.begin()" is an error. A forgotten
        # transaction could otherwise lose a change or hold a connection while an answer is sent.
        return async_sessionmaker(for_engine, expire_on_commit=False, autobegin=False)

    request_engine = engine(
        REQUEST_POOL_SIZE, REQUEST_POOL_OVERFLOW, REQUEST_POOL_WAIT_SECONDS, "web"
    )
    background_engine = engine(BACKGROUND_POOL_SIZE, 0, BACKGROUND_POOL_WAIT_SECONDS, "background")
    return Database(
        request_engine, background_engine, sessions(request_engine), sessions(background_engine)
    )
