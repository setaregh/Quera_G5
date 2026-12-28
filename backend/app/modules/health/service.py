"""The work behind the health route."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def check_health(session: AsyncSession) -> None:
    """Return if the database answers. One public service function is one transaction."""
    async with session.begin():
        await session.execute(text("SELECT 1"))
