"""The API's one database session dependency."""

from collections.abc import AsyncIterator
from typing import Annotated

from db.engine import get_session_maker
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession


async def get_session() -> AsyncIterator[AsyncSession]:
    """One session per request, closed when the request's handling ends."""
    async with get_session_maker()() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]
