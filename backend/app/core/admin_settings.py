"""Settings for migrations, scripts and administrator commands.

Never import this module from code the web process loads. Ruff rejects such imports, and
``tests/test_process_isolation.py`` checks the running process.
"""

from pathlib import Path

from pydantic import Field, SecretStr, ValidationError
from pydantic_settings import SettingsConfigDict

from app.core.config import (
    PROJECT_ROOT,
    WEB_ENV_FILE,
    ConfigurationError,
    DatabaseLocation,
    Environment,
    describe_problems,
)

ADMIN_ENV_FILE = PROJECT_ROOT / ".env.admin"


class AdminSettings(DatabaseLocation):
    """Administrative passwords, plus the database location shared with the web process."""

    # The later file wins. Web-only settings in .env are ignored rather than rejected.
    model_config = SettingsConfigDict(
        env_file=(WEB_ENV_FILE, ADMIN_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
        hide_input_in_errors=True,
    )

    app_env: Environment = Environment.DEVELOPMENT
    postgres_password: SecretStr = Field(min_length=16)
    db_migrator_password: SecretStr = Field(min_length=16)
    db_readonly_password: SecretStr = Field(min_length=16)
    # Empty until the team approves the administrator commands.
    db_provisioner_password: SecretStr | None = Field(default=None, min_length=16)


def load_admin_settings(
    env_files: tuple[Path, ...] | None = (WEB_ENV_FILE, ADMIN_ENV_FILE),
) -> AdminSettings:
    """Read and check the admin settings, or raise ``ConfigurationError`` without any values."""
    try:
        return AdminSettings(_env_file=env_files)
    except ValidationError as error:
        raise ConfigurationError(describe_problems(error)) from None
