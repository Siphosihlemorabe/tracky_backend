"""Pydantic v2 schemas for the weekly review.

`ItemOut` and `TodayEntry` come from the items feature's published schemas — the
output contract of its service — not from its models.
"""

from pydantic import BaseModel

from app.features.items.schemas import ItemOut, TodayEntry


class ReviewSummary(BaseModel):
    """A read-only projection over items. The review stores nothing."""

    is_review_day: bool
    active: list[TodayEntry]
    stale: list[TodayEntry]
    shipped_this_week: list[ItemOut]
    parked: list[ItemOut]
    ideas: list[ItemOut]
    active_slots_free: int
