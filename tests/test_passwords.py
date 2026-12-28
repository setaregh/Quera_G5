"""Passwords are stored only as Argon2id hashes."""

import pytest

from app.core.passwords import hash_password, verify_password


def test_hash_hides_the_password_and_is_different_every_time() -> None:
    first, second = hash_password("a password"), hash_password("a password")

    assert first.startswith("$argon2id$")
    assert "a password" not in first
    assert first != second


def test_only_the_right_password_matches() -> None:
    password_hash = hash_password("a password")

    assert verify_password("a password", password_hash)
    assert not verify_password("A password", password_hash)
    assert not verify_password("", password_hash)


@pytest.mark.parametrize("damaged", ["", "a password", "$argon2id$v=19$broken"])
def test_damaged_hash_matches_nothing(damaged: str) -> None:
    assert not verify_password("a password", damaged)
