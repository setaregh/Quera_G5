"""Fixtures shared by every test."""

import os

import pytest

from app.core.admin_settings import AdminSettings
from app.core.config import WebSettings

SETTING_NAMES = {name.upper() for name in WebSettings.model_fields | AdminSettings.model_fields}


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove the developer's own settings, so tests behave the same on every machine."""
    for name in list(os.environ):
        if name.upper() in SETTING_NAMES:
            monkeypatch.delenv(name)
