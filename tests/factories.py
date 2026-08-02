"""Helpers for building items in tests.

Everything goes through the service, so fixtures cannot create states the domain
rules forbid.
"""

from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.features.items import service
from app.features.items.models import Item, ItemStatus

USER_ID = 1


async def make_idea(
    session: AsyncSession,
    name: str = "an idea",
    *,
    learning_goal: str | None = "learn the thing",
    next_action: str | None = "do the thing",
    user_id: int = USER_ID,
) -> Item:
    return await service.create_item(
        session,
        user_id,
        name=name,
        learning_goal=learning_goal,
        next_action=next_action,
    )


async def make_active(
    session: AsyncSession,
    name: str = "an active thing",
    *,
    next_action_set_at: datetime | None = None,
    user_id: int = USER_ID,
) -> Item:
    """Create an item and activate it, optionally backdating the next-action stamp."""
    item = await make_idea(session, name, user_id=user_id)
    item = await service.change_status(session, user_id, item.id, ItemStatus.ACTIVE)
    if next_action_set_at is not None:
        item.next_action_set_at = next_action_set_at
        await session.commit()
        await session.refresh(item)
    return item
