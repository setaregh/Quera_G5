"""What routes ask for when they need the database."""

from collections.abc import AsyncIterator
from typing import Annotated, cast

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.engine import Database


def get_database(request: Request) -> Database:
    return cast("Database", request.app.state.database)


DatabaseDep = Annotated[Database, Depends(get_database)]


async def get_session(database: DatabaseDep) -> AsyncIterator[AsyncSession]:
    async with database.request_sessions() as session:
        yield session


# For normal routes. A route that streams must ask for DatabaseDep instead and open short sessions,
# because this one stays open until the whole answer is sent.
SessionDep = Annotated[AsyncSession, Depends(get_session)]
