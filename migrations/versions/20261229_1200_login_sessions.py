"""Add revocable login sessions.

Revision ID: d84a91e67f02
Revises: 0fe31b8ff737
"""

import sqlalchemy as sa
from alembic import op

revision: str = "d84a91e67f02"
down_revision: str | None = "0fe31b8ff737"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "login_sessions",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_login_sessions")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_login_sessions_user_id"), ondelete="RESTRICT"
        ),
        sa.CheckConstraint("expires_at > created_at", name=op.f("ck_login_sessions_expiry")),
    )
    op.create_index(op.f("ix_login_sessions_user_id"), "login_sessions", ["user_id"])
    # The default rights allow SELECT and INSERT. Restrict INSERT and allow only revocation.
    op.execute("REVOKE INSERT ON login_sessions FROM app_user")
    op.execute("GRANT INSERT (user_id, expires_at, revoked_at) ON login_sessions TO app_user")
    op.execute("GRANT UPDATE (revoked_at) ON login_sessions TO app_user")


def downgrade() -> None:
    op.drop_table("login_sessions")
