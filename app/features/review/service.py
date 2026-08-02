"""Weekly review logic. Review day is Sunday (app.core.rules.REVIEW_WEEKDAY).

Reads items through their service, never through their models. Writes nothing.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rules import MAX_ACTIVE_ITEMS, REVIEW_WEEKDAY, REVIEW_WINDOW_DAYS
from app.features.items import service as items_service
from app.features.items.models import ItemStatus
from app.features.review.schemas import ReviewSummary


async def review_summary(
    session: AsyncSession, user_id: int, now: datetime | None = None
) -> ReviewSummary:
    """`now` is injectable so the Sunday rule is testable without a global clock."""
    now = now or datetime.now(UTC)

    active = await items_service.today(session, user_id, now=now)
    shipped_this_week = await items_service.list_shipped_since(
        session, user_id, now - timedelta(days=REVIEW_WINDOW_DAYS)
    )

    return ReviewSummary(
        is_review_day=now.weekday() == REVIEW_WEEKDAY,
        active=active,
        # Same threshold as Today, imported once, never recomputed here.
        stale=[entry for entry in active if entry.is_stale],
        shipped_this_week=shipped_this_week,
        parked=await items_service.list_items(
            session, user_id, statuses=[ItemStatus.PARKED]
        ),
        ideas=await items_service.list_items(
            session, user_id, statuses=[ItemStatus.IDEA]
        ),
        active_slots_free=MAX_ACTIVE_ITEMS - len(active),
    )
