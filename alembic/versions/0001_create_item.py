"""create item

Revision ID: 0001
Revises:
Create Date: 2026-08-02

Hand-written. See specs/items.md for the reasoning behind each constraint.

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "item",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("next_action", sa.Text(), nullable=True),
        sa.Column("next_action_set_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("learning_goal", sa.Text(), nullable=True),
        sa.Column("repo_full_name", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("shipped_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('idea', 'active', 'parked', 'shipped', 'archived')",
            name="ck_item_status",
        ),
        sa.CheckConstraint("btrim(name) <> ''", name="ck_item_name_not_blank"),
        sa.CheckConstraint(
            "status <> 'active' OR ("
            "learning_goal IS NOT NULL AND btrim(learning_goal) <> '' AND "
            "next_action IS NOT NULL AND btrim(next_action) <> '' AND "
            "next_action_set_at IS NOT NULL)",
            name="ck_item_active_requires_goal_and_action",
        ),
        sa.CheckConstraint(
            "status <> 'shipped' OR shipped_at IS NOT NULL",
            name="ck_item_shipped_requires_shipped_at",
        ),
    )
    op.create_index("ix_item_user_id", "item", ["user_id"])
    # Serves the Today query: filter on user and status, order on the stamp.
    op.create_index(
        "ix_item_user_status_next_action",
        "item",
        ["user_id", "status", "next_action_set_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_item_user_status_next_action", table_name="item")
    op.drop_index("ix_item_user_id", table_name="item")
    op.drop_table("item")
