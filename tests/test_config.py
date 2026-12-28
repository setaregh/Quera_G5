"""The settings refuse missing, weak or misplaced secrets, and never reveal them."""

import re
from pathlib import Path

import pytest

from app.core.admin_settings import AdminSettings, load_admin_settings
from app.core.config import (
    ADMIN_SECRET_NAMES,
    PROJECT_ROOT,
    ConfigurationError,
    WebSettings,
    load_web_settings,
)
from tests.web import REQUIRED_SETTINGS


def test_missing_settings_are_all_named() -> None:
    with pytest.raises(ConfigurationError) as caught:
        load_web_settings(env_file=None)

    for name in REQUIRED_SETTINGS:
        assert name in str(caught.value)


@pytest.mark.usefixtures("required_settings")
@pytest.mark.parametrize("name", ["DB_PASSWORD", "JWT_SECRET"])
@pytest.mark.parametrize("weak_value", ["", "short-value"])
def test_weak_secret_is_refused_without_showing_it(
    monkeypatch: pytest.MonkeyPatch, name: str, weak_value: str
) -> None:
    monkeypatch.setenv(name, weak_value)

    with pytest.raises(ConfigurationError, match=name) as caught:
        load_web_settings(env_file=None)

    if weak_value:
        assert weak_value not in str(caught.value)


@pytest.mark.usefixtures("required_settings")
def test_secrets_are_masked_when_printed() -> None:
    settings = load_web_settings(env_file=None)

    for text in (repr(settings), str(settings.model_dump()), settings.model_dump_json()):
        assert REQUIRED_SETTINGS["DB_PASSWORD"] not in text
        assert REQUIRED_SETTINGS["JWT_SECRET"] not in text


@pytest.mark.usefixtures("required_settings")
@pytest.mark.parametrize("name", sorted(ADMIN_SECRET_NAMES))
def test_web_refuses_admin_password_in_environment(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.setenv(name, "an-administrative-password")

    with pytest.raises(ConfigurationError, match=name) as caught:
        load_web_settings(env_file=None)

    assert "an-administrative-password" not in str(caught.value)


@pytest.mark.usefixtures("required_settings")
@pytest.mark.parametrize("line", ["DB_MIGRATOR_PASSWORD=an-admin-password", "DB_PROT=5433"])
def test_web_env_file_refuses_admin_passwords_and_typos(tmp_path: Path, line: str) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(f"{line}\n", encoding="utf-8")

    with pytest.raises(ConfigurationError, match=line.partition("=")[0]) as caught:
        load_web_settings(env_file=env_file)

    assert line.partition("=")[2] not in str(caught.value)


def test_admin_settings_share_the_location_but_not_the_web_secrets(tmp_path: Path) -> None:
    web_file, admin_file = tmp_path / ".env", tmp_path / ".env.admin"
    web_file.write_text(
        "APP_ENV=test\nDB_PORT=6000\nJWT_SECRET=only-for-the-web-process\n", encoding="utf-8"
    )
    admin_file.write_text(
        "POSTGRES_PASSWORD=postgres-test-password\n"
        "DB_MIGRATOR_PASSWORD=migrator-test-password\n"
        "DB_READONLY_PASSWORD=readonly-test-password\n",
        encoding="utf-8",
    )

    settings = load_admin_settings(env_files=(web_file, admin_file))

    assert settings.db_port == 6000
    assert settings.db_migrator_password.get_secret_value() == "migrator-test-password"
    assert settings.db_provisioner_password is None
    assert not hasattr(settings, "jwt_secret")


def test_admin_constant_covers_every_admin_password() -> None:
    passwords = {name.upper() for name in AdminSettings.model_fields if name.endswith("password")}

    assert passwords == ADMIN_SECRET_NAMES


@pytest.mark.usefixtures("required_settings")
def test_production_needs_an_encrypted_database_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(ConfigurationError, match="DB_SSL"):
        load_web_settings(env_file=None)

    monkeypatch.setenv("DB_SSL", "verify-full")
    load_web_settings(env_file=None)


def test_example_file_lists_every_web_setting() -> None:
    text = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
    listed = set(re.findall(r"^([A-Z_]+)=", text, re.MULTILINE))

    # Uvicorn reads this one from the real environment, never from the file.
    assert listed == {name.upper() for name in WebSettings.model_fields} - {"WEB_CONCURRENCY"}


@pytest.mark.parametrize("file_name", [".env.example", ".env.admin.example"])
def test_example_files_contain_no_secret_values(file_name: str) -> None:
    lines = (PROJECT_ROOT / file_name).read_text(encoding="utf-8").splitlines()
    secrets = [line for line in lines if "PASSWORD=" in line or "SECRET=" in line]

    assert secrets
    assert all(line.endswith("=") for line in secrets)
