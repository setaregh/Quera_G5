"""Entry point of the web process."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

from app.core.background import BackgroundWork
from app.core.config import WebSettings, load_web_settings
from app.core.error_handlers import add_error_handlers
from app.core.logging import configure_logging
from app.core.request_context import RequestContextMiddleware
from app.db.engine import create_database
from app.db.leases import sweep_expired_runs
from app.db.startup import check_setup
from app.modules.health.router import router as health_router

# Add the router of a new feature here.
FEATURE_ROUTERS = (health_router,)


def create_app(settings: WebSettings | None = None) -> FastAPI:
    """Build the application. Raises ``ConfigurationError`` if its settings are not usable."""
    settings = settings or load_web_settings()
    configure_logging(settings.app_env)

    app = FastAPI(title="Lost items API", lifespan=lifespan)
    app.state.settings = settings
    app.add_middleware(RequestContextMiddleware)
    add_error_handlers(app)

    api = APIRouter(prefix="/api")
    for router in FEATURE_ROUTERS:
        api.include_router(router)
    app.include_router(api)
    return app


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Open the database before the first request. Stop in the opposite order after the last one."""
    database = create_database(app.state.settings)
    background = BackgroundWork()
    try:
        await check_setup(database, app.state.settings)
        app.state.database = database
        app.state.background = background
        background.start(sweep_expired_runs(database.background_sessions), "sweep")
        yield
    finally:
        # Background work still needs the database to save its last state.
        await background.stop()
        await database.close()
