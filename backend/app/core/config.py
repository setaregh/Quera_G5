"""Settings for the web process.

The web process knows only its own database password. Administrative passwords live in
``.env.admin`` and are read by ``app.core.admin_settings``, which web code must not import.
"""

import os
from collections.abc import Mapping
from enum import StrEnum
from pathlib import Path
from typing import Self

from pydantic import Field, SecretStr, ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

PROJECT_ROOT = Path(__file__).resolve().parents[3]
WEB_ENV_FILE = PROJECT_ROOT / ".env"

ADMIN_SECRET_NAMES = frozenset(
    {
        "POSTGRES_PASSWORD",
        "DB_MIGRATOR_PASSWORD",
        "DB_PROVISIONER_PASSWORD",
        "DB_READONLY_PASSWORD",
    }
)


class ConfigurationError(Exception):
    """The process must not start with its current settings."""


class Environment(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


class DatabaseEncryption(StrEnum):
    """How the connection to PostgreSQL is protected. The names are PostgreSQL's own."""

    DISABLE = "disable"
    REQUIRE = "require"
    VERIFY_FULL = "verify-full"


class DatabaseLocation(BaseSettings):
    """Where the database is. Holds no secrets, so every kind of process may use it."""

    db_host: str = "127.0.0.1"
    db_port: int = Field(default=5432, ge=1, le=65535)
    db_name: str = Field(default="lost_items", min_length=1)


class WebSettings(DatabaseLocation):
    """Everything the web process needs to start."""

    model_config = SettingsConfigDict(
        env_file=WEB_ENV_FILE,
        env_file_encoding="utf-8",
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
    )

    app_env: Environment = Environment.DEVELOPMENT
    db_password: SecretStr = Field(min_length=16)
    jwt_secret: SecretStr = Field(min_length=32)
    db_ssl: DatabaseEncryption = DatabaseEncryption.DISABLE

    # Uvicorn itself reads WEB_CONCURRENCY to decide how many workers it starts.
    web_concurrency: int = Field(default=1, ge=1)
    # Across all servers together. The startup check compares it with the database role's limit.
    max_web_workers: int = Field(default=2, ge=1)

    @model_validator(mode="after")
    def require_encryption_in_production(self) -> Self:
        if self.app_env is Environment.PRODUCTION and self.db_ssl is DatabaseEncryption.DISABLE:
            raise ValueError("DB_SSL must be require or verify-full in production")
        return self

    def database_url(self) -> URL:
        """Address for ``app_user``, the only role the web process may use."""
        return URL.create(
            "postgresql+asyncpg",
            username="app_user",
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )


def load_web_settings(env_file: Path | None = WEB_ENV_FILE) -> WebSettings:
    """Read and check the web settings, or raise ``ConfigurationError`` without any values."""
    reject_admin_secrets(os.environ)
    try:
        return WebSettings(_env_file=env_file)
    except ValidationError as error:
        raise ConfigurationError(describe_problems(error)) from None


def reject_admin_secrets(environment: Mapping[str, str]) -> None:
    """Refuse to run while an administrative password is visible to this process."""
    found = sorted(ADMIN_SECRET_NAMES.intersection(name.upper() for name in environment))
    if found:
        raise ConfigurationError(
            f"The web process must not receive administrative passwords: {', '.join(found)}. "
            "Remove them from its environment. They belong in .env.admin only."
        )


def describe_problems(error: ValidationError) -> str:
    """List each invalid setting by name. Values are left out because they may be secrets."""
    lines = ["Invalid settings:"]
    for problem in error.errors(include_input=False, include_url=False):
        name = ".".join(str(part) for part in problem["loc"]).upper()
        lines.append(f"  {name}: {problem['msg']}" if name else f"  {problem['msg']}")
    return "\n".join(lines)
