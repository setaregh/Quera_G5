"""Settings for the web process, and what they share with those of the commands.

The web process knows only its own database password. Administrative passwords live in
``.env.admin`` and are read by ``app.core.admin_settings``, which web code must not import.
"""

import os
from collections.abc import Mapping
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Self

from pydantic import Field, SecretStr, ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

from app.core.cli import CommandError

PROJECT_ROOT = Path(__file__).resolve().parents[3]
WEB_ENV_FILE = PROJECT_ROOT / ".env"

WEB_ROLE = "app_user"

ADMIN_SECRET_NAMES = frozenset(
    {
        "POSTGRES_PASSWORD",
        "DB_MIGRATOR_PASSWORD",
        "DB_PROVISIONER_PASSWORD",
        "DB_READONLY_PASSWORD",
    }
)

DatabasePassword = Annotated[SecretStr, Field(min_length=16)]


class ConfigurationError(CommandError):
    """The process must not start with its current settings or database."""


class Environment(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


class DatabaseEncryption(StrEnum):
    """How the connection to PostgreSQL is protected. The names are PostgreSQL's own."""

    DISABLE = "disable"
    REQUIRE = "require"
    VERIFY_FULL = "verify-full"


class AssistantMode(StrEnum):
    """Where the assistant's answers come from."""

    MOCK = "mock"
    LIVE = "live"


class CommonSettings(BaseSettings):
    """The environment and how to reach the database. Holds no secrets."""

    model_config = SettingsConfigDict(
        env_file_encoding="utf-8", frozen=True, hide_input_in_errors=True
    )

    app_env: Environment
    db_host: str = "127.0.0.1"
    db_port: int = Field(default=5432, ge=1, le=65535)
    db_name: str = Field(default="lost_items", min_length=1)
    db_ssl: DatabaseEncryption = DatabaseEncryption.DISABLE

    @model_validator(mode="after")
    def require_encryption_in_production(self) -> Self:
        if self.app_env is Environment.PRODUCTION and self.db_ssl is DatabaseEncryption.DISABLE:
            raise ValueError("DB_SSL must be require or verify-full in production")
        return self

    @property
    def database_is_local(self) -> bool:
        return self.db_host in {"127.0.0.1", "::1", "localhost"}

    def for_database(self, name: str) -> Self:
        """The same settings, for another database on the same server."""
        return self.model_copy(update={"db_name": name})

    def url(self, role: str, password: SecretStr) -> URL:
        return URL.create(
            "postgresql+asyncpg",
            username=role,
            password=password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
            query={"ssl": self.db_ssl.value},
        )


class WebSettings(CommonSettings):
    """Everything the web process needs to start."""

    model_config = SettingsConfigDict(extra="forbid")

    db_password: DatabasePassword
    jwt_secret: SecretStr = Field(min_length=32)

    # Uvicorn itself reads WEB_CONCURRENCY to decide how many workers it starts.
    web_concurrency: int = Field(default=1, ge=1)
    # Across all servers together
    max_web_workers: int = Field(default=2, ge=1)

    # The assistant. "mock" needs neither internet nor key.
    ai_mode: AssistantMode = AssistantMode.MOCK
    ai_base_url: str = Field(default="https://openrouter.ai/api/v1", pattern=r"^https?://")
    ai_api_key: SecretStr = SecretStr("")
    ai_model: str = ""
    ai_disable_thinking: bool = False

    @model_validator(mode="after")
    def require_model_when_live(self) -> Self:
        if self.ai_mode is AssistantMode.LIVE and not (
            self.ai_api_key.get_secret_value() and self.ai_model
        ):
            raise ValueError("AI_API_KEY and AI_MODEL are required when AI_MODE is live")
        return self

    def database_url(self) -> URL:
        return self.url(WEB_ROLE, self.db_password)


def load_web_settings(env_file: Path | None = WEB_ENV_FILE) -> WebSettings:
    """Read and check the web settings, or raise ``ConfigurationError`` without any values."""
    reject_admin_secrets(os.environ)
    return read_settings(WebSettings, env_file)


def reject_admin_secrets(environment: Mapping[str, str]) -> None:
    """Refuse to run while an administrative password is visible to this process."""
    found = sorted(ADMIN_SECRET_NAMES.intersection(name.upper() for name in environment))
    if found:
        raise ConfigurationError(
            f"The web process must not receive administrative passwords: {', '.join(found)}. "
            "Remove them from its environment. They belong in .env.admin only."
        )


def read_settings[S: CommonSettings](
    settings_class: type[S], env_file: Path | tuple[Path, ...] | None
) -> S:
    """List every invalid setting by name. Values are left out because they may be secrets."""
    try:
        return settings_class(_env_file=env_file)
    except ValidationError as error:
        lines = ["Invalid settings:"]
        for problem in error.errors(include_input=False, include_url=False):
            name = ".".join(str(part) for part in problem["loc"]).upper()
            lines.append(f"  {name}: {problem['msg']}" if name else f"  {problem['msg']}")
        raise ConfigurationError("\n".join(lines)) from None
