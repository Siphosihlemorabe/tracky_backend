"""Pydantic v2 schemas for items — request bodies in, view models out.

`ItemOut` is the shape other features and the templates are allowed to depend on.
Reaching for `models.Item` across a feature boundary is not.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    name: str
    status: str
    next_action: str | None
    next_action_set_at: datetime | None
    learning_goal: str | None
    repo_full_name: str | None
    created_at: datetime
    shipped_at: datetime | None


class TodayEntry(BaseModel):
    """An active item plus the derived staleness flag. Staleness is never stored."""

    model_config = ConfigDict(from_attributes=True)

    item: ItemOut
    is_stale: bool


class ItemDetail(BaseModel):
    """Everything the detail page needs, so the route stays a lookup and a render."""

    item: ItemOut
    is_stale: bool
    allowed_transitions: list[str]
