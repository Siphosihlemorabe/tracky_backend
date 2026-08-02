"""The weekly review projection. See specs/review.md."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rules import MAX_ACTIVE_ITEMS, STALE_AFTER_DAYS
from app.features.items import service as items_service
from app.features.items.models import ItemStatus
from app.features.review import service as review_service
from tests.factories import USER_ID, make_active, make_idea

SUNDAY = datetime(2026, 8, 2, 9, 0, tzinfo=UTC)
MONDAY = datetime(2026, 8, 3, 9, 0, tzinfo=UTC)
WEDNESDAY = datetime(2026, 8, 5, 9, 0, tzinfo=UTC)


# --- rule: review day is Sunday ------------------------------------------


async def test_sunday_is_the_review_day(session: AsyncSession) -> None:
    summary = await review_service.review_summary(session, USER_ID, now=SUNDAY)

    assert summary.is_review_day is True


@pytest.mark.parametrize("day", [MONDAY, WEDNESDAY])
async def test_other_days_are_not_the_review_day(
    session: AsyncSession, day: datetime
) -> None:
    summary = await review_service.review_summary(session, USER_ID, now=day)

    assert summary.is_review_day is False


async def test_the_review_is_readable_on_a_non_review_day(
    session: AsyncSession,
) -> None:
    """Refusing to render on a Monday would fail exactly when catching up late."""
    await make_active(session, "in flight")

    summary = await review_service.review_summary(session, USER_ID, now=MONDAY)

    assert [entry.item.name for entry in summary.active] == ["in flight"]


# --- content -------------------------------------------------------------


async def test_stale_is_the_subset_of_active_past_the_threshold(
    session: AsyncSession,
) -> None:
    await make_active(session, "fresh", next_action_set_at=SUNDAY - timedelta(days=2))
    await make_active(
        session, "stale", next_action_set_at=SUNDAY - timedelta(days=STALE_AFTER_DAYS)
    )

    summary = await review_service.review_summary(session, USER_ID, now=SUNDAY)

    assert [entry.item.name for entry in summary.stale] == ["stale"]
    assert len(summary.active) == 2


async def test_active_keeps_the_today_ordering(session: AsyncSession) -> None:
    await make_active(session, "newer", next_action_set_at=SUNDAY - timedelta(days=1))
    await make_active(session, "older", next_action_set_at=SUNDAY - timedelta(days=5))

    summary = await review_service.review_summary(session, USER_ID, now=SUNDAY)

    assert [entry.item.name for entry in summary.active] == ["older", "newer"]


async def test_shipped_this_week_covers_the_last_seven_days(
    session: AsyncSession,
) -> None:
    recent = await make_active(session, "shipped recently")
    await items_service.change_status(session, USER_ID, recent.id, ItemStatus.SHIPPED)
    recent.shipped_at = SUNDAY - timedelta(days=2)

    old = await make_active(session, "shipped ages ago")
    await items_service.change_status(session, USER_ID, old.id, ItemStatus.SHIPPED)
    old.shipped_at = SUNDAY - timedelta(days=30)
    await session.commit()

    summary = await review_service.review_summary(session, USER_ID, now=SUNDAY)

    assert [item.name for item in summary.shipped_this_week] == ["shipped recently"]


async def test_parked_and_ideas_are_listed(session: AsyncSession) -> None:
    parked = await make_active(session, "on the shelf")
    await items_service.change_status(session, USER_ID, parked.id, ItemStatus.PARKED)
    await make_idea(session, "someday")

    summary = await review_service.review_summary(session, USER_ID, now=SUNDAY)

    assert [item.name for item in summary.parked] == ["on the shelf"]
    assert [item.name for item in summary.ideas] == ["someday"]


async def test_archived_items_never_appear(session: AsyncSession) -> None:
    shipped = await make_active(session, "shipped then archived")
    await items_service.change_status(session, USER_ID, shipped.id, ItemStatus.SHIPPED)
    shipped.shipped_at = SUNDAY - timedelta(days=1)
    await session.commit()
    await items_service.change_status(session, USER_ID, shipped.id, ItemStatus.ARCHIVED)

    summary = await review_service.review_summary(session, USER_ID, now=SUNDAY)

    assert summary.shipped_this_week == []
    assert summary.parked == []
    assert summary.ideas == []


async def test_free_active_slots_are_reported(session: AsyncSession) -> None:
    await make_active(session, "one")

    summary = await review_service.review_summary(session, USER_ID, now=SUNDAY)

    assert summary.active_slots_free == MAX_ACTIVE_ITEMS - 1


async def test_an_empty_review_is_empty_not_an_error(session: AsyncSession) -> None:
    summary = await review_service.review_summary(session, USER_ID, now=SUNDAY)

    assert summary.active == []
    assert summary.stale == []
    assert summary.shipped_this_week == []
    assert summary.active_slots_free == MAX_ACTIVE_ITEMS
