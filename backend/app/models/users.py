"""Passengers and support operators."""

from sqlalchemy import CheckConstraint, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, HasCreatedAt, HasId, HasUpdatedAt, TextEnum, one_of
from app.db.enums import UserRole


class User(HasId, HasCreatedAt, HasUpdatedAt, Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("username"),
        CheckConstraint(one_of("role", UserRole), name="role"),
    )

    username: Mapped[str]
    # The web role cannot read this column. Login uses the get_login_credentials function.
    password_hash: Mapped[str] = mapped_column(deferred=True, deferred_raiseload=True)
    full_name: Mapped[str]
    role: Mapped[UserRole] = mapped_column(TextEnum(UserRole))
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
