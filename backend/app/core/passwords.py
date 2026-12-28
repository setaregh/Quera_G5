"""Password hashing with Argon2id.

Both functions take tens of milliseconds on purpose. In async code, call them through
``asyncio.to_thread`` so that other requests keep running.
"""

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Tell whether the password belongs to the hash. A damaged hash matches nothing."""
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False
