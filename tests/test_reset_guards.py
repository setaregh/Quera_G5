"""The reset command refuses before it touches anything."""

import pytest
from pydantic import SecretStr

from app.core.admin_settings import AdminSettings
from app.core.cli import CommandError
from app.core.config import DatabaseEncryption, Environment
from scripts.reset_dev_db import check_allowed, confirm


def settings(environment: Environment, host: str = "127.0.0.1") -> AdminSettings:
    password = SecretStr("a-password-for-tests")
    return AdminSettings(
        _env_file=None,
        app_env=environment,
        db_host=host,
        db_ssl=DatabaseEncryption.REQUIRE,
        postgres_password=password,
        db_migrator_password=password,
        db_readonly_password=password,
    )


def test_development_on_this_machine_is_allowed() -> None:
    check_allowed(settings(Environment.DEVELOPMENT))


@pytest.mark.parametrize("environment", [Environment.PRODUCTION, Environment.TEST])
def test_other_environments_are_refused(environment: Environment) -> None:
    with pytest.raises(CommandError, match="only in development"):
        check_allowed(settings(environment))


@pytest.mark.parametrize("host", ["db.example.com", "10.0.0.5", "127.0.0.1.example.com"])
def test_other_machines_are_refused(host: str) -> None:
    with pytest.raises(CommandError, match="on this machine"):
        check_allowed(settings(Environment.DEVELOPMENT, host))


def test_typing_the_database_name_confirms(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("builtins.input", lambda _question: " lost_items ")

    confirm("lost_items")


@pytest.mark.parametrize("answer", ["", "y", "yes", "lost_items_test", "LOST_ITEMS"])
def test_any_other_answer_cancels(monkeypatch: pytest.MonkeyPatch, answer: str) -> None:
    monkeypatch.setattr("builtins.input", lambda _question: answer)

    with pytest.raises(CommandError, match="Nothing was deleted"):
        confirm("lost_items")


def test_running_without_a_terminal_cancels(monkeypatch: pytest.MonkeyPatch) -> None:
    def closed(_question: str) -> str:
        raise EOFError

    monkeypatch.setattr("builtins.input", closed)

    with pytest.raises(CommandError, match="Nothing was deleted"):
        confirm("lost_items")
