"""Shared FastAPI dependencies."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.db import SessionLocal


async def get_session() -> AsyncIterator[AsyncSession]:
    """One session per request. Services commit; this only guarantees close."""
    async with SessionLocal() as session:
        yield session


def get_user_id() -> int:
    """Hardcoded until GitHub OAuth arrives. A second user is a filter, not a rewrite."""
    return settings.single_user_id


SessionDep = Annotated[AsyncSession, Depends(get_session)]
UserIdDep = Annotated[int, Depends(get_user_id)]
