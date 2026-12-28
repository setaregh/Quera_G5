"""Start the web application in a process of its own, as a server would."""

import os
import subprocess
import sys

START_APP = """
import sys
from app.core.config import load_web_settings
from app.main import create_app

create_app(load_web_settings(env_file=None))
print(*(name for name in sys.modules if name.startswith("app")), sep="\\n")
"""

WEB_SECRETS = {
    "DB_PASSWORD": "a-test-database-password",
    "JWT_SECRET": "a-test-signing-secret-of-32-characters",
}


def start_app(extra_environment: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", START_APP],
        env=os.environ | extra_environment,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def test_web_process_loads_no_admin_code() -> None:
    result = start_app(WEB_SECRETS)

    assert result.returncode == 0, result.stderr
    loaded = result.stdout.split()
    assert "app.main" in loaded
    assert "app.core.admin_settings" not in loaded
    assert not [name for name in loaded if name.endswith(".commands")]


def test_web_process_exits_without_its_secrets() -> None:
    result = start_app({})

    assert result.returncode != 0
    assert "DB_PASSWORD" in result.stderr
    assert "JWT_SECRET" in result.stderr


def test_web_process_exits_when_given_an_admin_password() -> None:
    result = start_app(WEB_SECRETS | {"DB_MIGRATOR_PASSWORD": "an-administrative-password"})

    assert result.returncode != 0
    assert "DB_MIGRATOR_PASSWORD" in result.stderr
    assert "an-administrative-password" not in result.stderr
