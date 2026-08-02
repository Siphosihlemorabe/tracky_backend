"""SQLAlchemy models for `item`.

The check constraints here are backstops. The enforcement point is service.py —
see specs/items.md.
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class ItemStatus(StrEnum):
    IDEA = "idea"
    ACTIVE = "active"
    PARKED = "parked"
    SHIPPED = "shipped"
    ARCHIVED = "archived"


#: Allowed transitions. Anything absent here is rejected.
ALLOWED_TRANSITIONS: dict[ItemStatus, frozenset[ItemStatus]] = {
    ItemStatus.IDEA: frozenset({ItemStatus.ACTIVE, ItemStatus.ARCHIVED}),
    ItemStatus.ACTIVE: frozenset(
        {ItemStatus.SHIPPED, ItemStatus.PARKED, ItemStatus.ARCHIVED}
    ),
    ItemStatus.PARKED: frozenset({ItemStatus.ACTIVE, ItemStatus.ARCHIVED}),
    ItemStatus.SHIPPED: frozenset({ItemStatus.ARCHIVED}),
    ItemStatus.ARCHIVED: frozenset(),
}


class Item(Base):
    __tablename__ = "item"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default=ItemStatus.IDEA.value
    )
    next_action: Mapped[str | None] = mapped_column(Text)
    next_action_set_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    learning_goal: Mapped[str | None] = mapped_column(Text)
    # Unused until slice 2; the column is in the documented schema.
    repo_full_name: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    shipped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint(
            "status IN ('idea', 'active', 'parked', 'shipped', 'archived')",
            name="ck_item_status",
        ),
        CheckConstraint("btrim(name) <> ''", name="ck_item_name_not_blank"),
        CheckConstraint(
            "status <> 'active' OR ("
            "learning_goal IS NOT NULL AND btrim(learning_goal) <> '' AND "
            "next_action IS NOT NULL AND btrim(next_action) <> '' AND "
            "next_action_set_at IS NOT NULL)",
            name="ck_item_active_requires_goal_and_action",
        ),
        CheckConstraint(
            "status <> 'shipped' OR shipped_at IS NOT NULL",
            name="ck_item_shipped_requires_shipped_at",
        ),
        # Serves the Today query: filter on user and status, order on the stamp.
        Index(
            "ix_item_user_status_next_action",
            "user_id",
            "status",
            "next_action_set_at",
        ),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Item id={self.id} status={self.status!r} name={self.name!r}>"
