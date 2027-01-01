"""Entry point of the web process."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

from app.core.background import BackgroundWork
from app.core.config import WebSettings, load_web_settings
from app.core.logging import configure_logging
from app.core.request_context import RequestContextMiddleware
from app.db.engine import create_database
from app.db.leases import sweep_expired_runs
from app.db.startup import check_setup
from app.dependencies import Resources, provide
from app.error_handlers import add_error_handlers
from app.modules.auth.router import router as auth_router
from app.modules.cases.router import router as cases_router
from app.modules.chat.model import create_model
from app.modules.chat.router import router as chat_router
from app.modules.health.router import router as health_router
from app.modules.items.router import router as items_router
from app.modules.operator_requests.router import router as operator_requests_router
from app.modules.reservations.router import router as reservations_router
from app.modules.summaries.model import create_summary_model
from app.modules.summaries.router import router as summaries_router
from app.modules.support.router import router as support_router
from app.modules.trips.router import router as trips_router

FEATURE_ROUTERS = (
    health_router,
    items_router,
    auth_router,
    trips_router,
    reservations_router,
    cases_router,
    chat_router,
    operator_requests_router,
    support_router,
    summaries_router,
)


def create_app(settings: WebSettings | None = None) -> FastAPI:
    """Build the application. Raises ``ConfigurationError`` if its settings are not usable."""
    settings = settings or load_web_settings()
    configure_logging(settings.app_env)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        """Open the database before the first request. Stop in the opposite order after the last."""
        database = create_database(settings)
        background = BackgroundWork()
        try:
            await check_setup(database, settings)
            models = create_model(settings), create_summary_model(settings)
            provide(app, Resources(settings, database, background, *models))
            background.start(sweep_expired_runs(database.background_sessions), "sweep")
            yield
        finally:
            await background.stop()
            await database.close()

    app = FastAPI(title="Lost items API", lifespan=lifespan)
    app.add_middleware(RequestContextMiddleware)
    add_error_handlers(app)

    api = APIRouter(prefix="/api")
    for router in FEATURE_ROUTERS:
        api.include_router(router)
    app.include_router(api)
    return app
