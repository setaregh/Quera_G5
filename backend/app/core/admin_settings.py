"""Settings for migrations, scripts and administrator commands.

Never import this module from code the web process loads. Ruff rejects such imports, and
``tests/test_process_isolation.py`` checks the running process.
"""

from pathlib import Path

from pydantic_settings import SettingsConfigDict
from sqlalchemy import URL

from app.core.config import (
    PROJECT_ROOT,
    WEB_ENV_FILE,
    CommonSettings,
    DatabasePassword,
    read_settings,
)

ADMIN_ENV_FILE = PROJECT_ROOT / ".env.admin"


class AdminSettings(CommonSettings):
    """Administrative passwords, plus the settings shared with the web process."""

    # .env also contains settings that only the web process knows.
    model_config = SettingsConfigDict(extra="ignore")

    postgres_password: DatabasePassword
    db_migrator_password: DatabasePassword
    db_readonly_password: DatabasePassword
    # Empty until the team approves the administrator commands.
    db_provisioner_password: DatabasePassword | None = None

    def migrator_url(self) -> URL:
        """Address for ``app_migrator``, the owner of every table."""
        return self.url("app_migrator", self.db_migrator_password)

    def readonly_url(self) -> URL:
        """Address for ``app_readonly``, which cannot change anything."""
        return self.url("app_readonly", self.db_readonly_password)


def load_admin_settings(
    env_files: tuple[Path, ...] | None = (WEB_ENV_FILE, ADMIN_ENV_FILE),
) -> AdminSettings:
    """Read and check the admin settings, or raise ``ConfigurationError`` without any values.

    The later file wins.
    """
    return read_settings(AdminSettings, env_files)
