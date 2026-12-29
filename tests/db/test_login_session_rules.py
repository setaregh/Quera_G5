"""A login session must expire after it is created."""

from datetime import UTC, datetime, timedelta

from tests.db.records import Records, refused_by


async def test_session_must_expire_after_creation(records: Records) -> None:
    now = datetime.now(UTC)
    with refused_by("ck_login_sessions_expiry"):
        await records.insert(
            "login_sessions",
            {"user_id": await records.user(), "expires_at": now - timedelta(days=1)},
        )
