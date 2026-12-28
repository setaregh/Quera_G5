"""Passwords are stored only as Argon2id hashes."""

import pytest
from argon2.exceptions import VerificationError

from app.core.passwords import hash_password, verify_password


async def test_hash_hides_the_password_and_is_different_every_time() -> None:
    first, second = await hash_password("a password"), await hash_password("a password")

    assert first.startswith("$argon2id$")
    assert "a password" not in first
    assert first != second


async def test_only_the_right_password_matches() -> None:
    password_hash = await hash_password("a password")

    assert await verify_password("a password", password_hash)
    assert not await verify_password("A password", password_hash)
    assert not await verify_password("", password_hash)


async def test_damaged_hash_is_an_error_and_not_a_wrong_password() -> None:
    """Otherwise nobody would notice why a user cannot log in."""
    with pytest.raises(VerificationError):
        await verify_password("a password", "$argon2id$v=19$broken")
