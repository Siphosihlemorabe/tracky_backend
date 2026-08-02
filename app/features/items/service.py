"""Item business logic.

The invariants live here, with the check constraints in models.py as a backstop.
See specs/items.md. Every threshold comes from app.core.rules — no literals.
"""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rules import MAX_ACTIVE_ITEMS, STALE_AFTER_DAYS, TOO_MANY_ACTIVE_MESSAGE
from app.features.items.models import ALLOWED_TRANSITIONS, Item, ItemStatus
from app.features.items.schemas import ItemDetail, ItemOut, TodayEntry


class ItemError(Exception):
    """Base for every rejection the item domain can produce."""


class ItemNotFound(ItemError):
    pass


class InvalidItemName(ItemError):
    pass


class InvalidTransition(ItemError):
    pass


class TooManyActiveItems(ItemError):
    pass


class MissingLearningGoal(ItemError):
    pass


class MissingNextAction(ItemError):
    pass


def _clean(value: str | None) -> str | None:
    """Trim, and treat whitespace-only as absent. Applied before validation and
    before storage, so the two can never disagree."""
    if value is None:
        return None
    return value.strip() or None


def _now() -> datetime:
    return datetime.now(UTC)


# --- reads ---------------------------------------------------------------


async def get_item(session: AsyncSession, user_id: int, item_id: int) -> Item:
    item = await session.scalar(
        select(Item).where(Item.id == item_id, Item.user_id == user_id)
    )
    if item is None:
        raise ItemNotFound(f"No item {item_id}.")
    return item


async def get_item_detail(
    session: AsyncSession, user_id: int, item_id: int, now: datetime | None = None
) -> ItemDetail:
    item = await get_item(session, user_id, item_id)
    return ItemDetail(
        item=ItemOut.model_validate(item),
        is_stale=is_stale(item, now=now),
        allowed_transitions=sorted(
            status.value for status in ALLOWED_TRANSITIONS[ItemStatus(item.status)]
        ),
    )


async def list_items(
    session: AsyncSession,
    user_id: int,
    statuses: Sequence[ItemStatus] | None = None,
) -> list[ItemOut]:
    stmt = select(Item).where(Item.user_id == user_id)
    if statuses is not None:
        stmt = stmt.where(Item.status.in_([status.value for status in statuses]))
    stmt = stmt.order_by(Item.created_at.desc(), Item.id.desc())
    return [ItemOut.model_validate(item) for item in await session.scalars(stmt)]


async def list_shipped_since(
    session: AsyncSession, user_id: int, since: datetime
) -> list[ItemOut]:
    stmt = (
        select(Item)
        .where(
            Item.user_id == user_id,
            Item.status == ItemStatus.SHIPPED.value,
            Item.shipped_at >= since,
        )
        .order_by(Item.shipped_at.desc())
    )
    return [ItemOut.model_validate(item) for item in await session.scalars(stmt)]


async def count_active(
    session: AsyncSession, user_id: int, *, excluding_item_id: int | None = None
) -> int:
    stmt = (
        select(func.count())
        .select_from(Item)
        .where(Item.user_id == user_id, Item.status == ItemStatus.ACTIVE.value)
    )
    if excluding_item_id is not None:
        stmt = stmt.where(Item.id != excluding_item_id)
    return await session.scalar(stmt) or 0


def is_stale(item: Item | ItemOut, now: datetime | None = None) -> bool:
    """Derived, never stored: no column to keep fresh, no job to run."""
    if item.next_action_set_at is None:
        return False
    return (now or _now()) - item.next_action_set_at >= timedelta(days=STALE_AFTER_DAYS)


async def today(
    session: AsyncSession, user_id: int, now: datetime | None = None
) -> list[TodayEntry]:
    """Active items, oldest next action first — the Today ordering rule."""
    now = now or _now()
    stmt = (
        select(Item)
        .where(Item.user_id == user_id, Item.status == ItemStatus.ACTIVE.value)
        .order_by(Item.next_action_set_at.asc().nulls_last(), Item.id.asc())
    )
    return [
        TodayEntry(item=ItemOut.model_validate(item), is_stale=is_stale(item, now=now))
        for item in await session.scalars(stmt)
    ]


# --- writes --------------------------------------------------------------


async def create_item(
    session: AsyncSession,
    user_id: int,
    *,
    name: str,
    learning_goal: str | None = None,
    next_action: str | None = None,
    repo_full_name: str | None = None,
) -> Item:
    """Always created as an idea. Activating is a separate, validated call."""
    clean_name = _clean(name)
    if clean_name is None:
        raise InvalidItemName("An item needs a name.")

    action = _clean(next_action)
    item = Item(
        user_id=user_id,
        name=clean_name,
        status=ItemStatus.IDEA.value,
        learning_goal=_clean(learning_goal),
        next_action=action,
        next_action_set_at=_now() if action else None,
        repo_full_name=_clean(repo_full_name),
    )
    session.add(item)
    await session.commit()
    await session.refresh(item)
    return item


async def set_next_action(
    session: AsyncSession, user_id: int, item_id: int, next_action: str | None
) -> Item:
    """Setting a next action restamps the clock, even to the same text."""
    item = await get_item(session, user_id, item_id)
    action = _clean(next_action)

    if action is None and item.status == ItemStatus.ACTIVE:
        raise MissingNextAction("An active item must have a next action.")

    item.next_action = action
    item.next_action_set_at = _now() if action else None
    await session.commit()
    await session.refresh(item)
    return item


async def set_learning_goal(
    session: AsyncSession, user_id: int, item_id: int, learning_goal: str | None
) -> Item:
    item = await get_item(session, user_id, item_id)
    goal = _clean(learning_goal)

    if goal is None and item.status == ItemStatus.ACTIVE:
        raise MissingLearningGoal("An active item must have a learning goal.")

    item.learning_goal = goal
    await session.commit()
    await session.refresh(item)
    return item


async def change_status(
    session: AsyncSession, user_id: int, item_id: int, new_status: ItemStatus
) -> Item:
    item = await get_item(session, user_id, item_id)
    current = ItemStatus(item.status)
    target = ItemStatus(new_status)

    if target not in ALLOWED_TRANSITIONS[current]:
        raise InvalidTransition(f"{current.value} cannot become {target.value}.")

    if target is ItemStatus.ACTIVE:
        await _assert_can_activate(session, item)
    if target is ItemStatus.SHIPPED:
        # A shipped item has no next action; leaving one would read as stale forever.
        item.shipped_at = _now()
        item.next_action = None
        item.next_action_set_at = None

    item.status = target.value
    await session.commit()
    await session.refresh(item)
    return item


async def _assert_can_activate(session: AsyncSession, item: Item) -> None:
    if _clean(item.learning_goal) is None:
        raise MissingLearningGoal("An item needs a learning goal before it goes active.")
    if _clean(item.next_action) is None:
        raise MissingNextAction("An item needs a next action before it goes active.")

    # The item being activated must not count itself out of a free slot.
    if await count_active(session, item.user_id, excluding_item_id=item.id) >= (
        MAX_ACTIVE_ITEMS
    ):
        raise TooManyActiveItems(TOO_MANY_ACTIVE_MESSAGE)

    if item.next_action_set_at is None:
        item.next_action_set_at = _now()
