"""The web process never loads the code that knows administrative passwords."""

import os
import subprocess
import sys

from tests.web import REQUIRED_SETTINGS

START_APP = """
import sys
from app.core.config import load_web_settings
from app.main import create_app

create_app(load_web_settings(env_file=None))
print(*(name for name in sys.modules if name.startswith("app")), sep="\\n")
"""


def test_web_process_loads_no_admin_code() -> None:
    """In a process of its own, because the tests themselves load that code."""
    result = subprocess.run(
        [sys.executable, "-c", START_APP],
        env=os.environ | REQUIRED_SETTINGS,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    loaded = result.stdout.split()
    assert "app.main" in loaded
    assert "app.core.admin_settings" not in loaded
    assert not [name for name in loaded if name.endswith(".commands")]
