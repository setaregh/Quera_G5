"""Password hashing with Argon2id.

Hashing takes tens of milliseconds on purpose. Both functions do it in another thread, so that
other requests keep running.
"""

import asyncio

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_hasher = PasswordHasher()


async def hash_password(password: str) -> str:
    return await asyncio.to_thread(_hasher.hash, password)


async def verify_password(password: str, password_hash: str) -> bool:
    """Tell whether the password belongs to the hash. A damaged hash is an error."""
    try:
        return await asyncio.to_thread(_hasher.verify, password_hash, password)
    except VerifyMismatchError:
        return False
