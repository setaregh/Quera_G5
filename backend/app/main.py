"""Entry point of the web process."""

from fastapi import FastAPI

from app.core.config import WebSettings, load_web_settings


def create_app(settings: WebSettings | None = None) -> FastAPI:
    """Build the application. Raises ``ConfigurationError`` if its settings are not usable."""
    app = FastAPI(title="Lost items API")
    app.state.settings = settings or load_web_settings()
    return app
