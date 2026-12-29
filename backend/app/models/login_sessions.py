"""Revocable login sessions. JWTs themselves are never stored."""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, HasCreatedAt, HasId, references


class LoginSession(HasId, HasCreatedAt, Base):
    __tablename__ = "login_sessions"
    __table_args__ = (
        CheckConstraint("expires_at > created_at", name="expiry"),
        Index(None, "user_id"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(references("users.id"))
    expires_at: Mapped[datetime]
    revoked_at: Mapped[datetime | None]
