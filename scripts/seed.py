"""Seed the local database with a plausible set of items.

    python scripts/seed.py

Non-destructive: does nothing if the user already has items. Run
`alembic upgrade head` first.
"""

import asyncio
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import settings  # noqa: E402
from app.core.db import SessionLocal  # noqa: E402
from app.core.rules import STALE_AFTER_DAYS  # noqa: E402
from app.features.items import service  # noqa: E402
from app.features.items.models import ItemStatus  # noqa: E402


async def seed() -> None:
    user_id = settings.single_user_id

    async with SessionLocal() as session:
        if await service.list_items(session, user_id):
            print("Items already exist; leaving them alone.")
            return

        now = datetime.now(UTC)

        # The parked and shipped items pass through `active` on the way, so they
        # are seeded first — three active items fill the cap and nothing else
        # could be activated afterwards. That is the rule working, not a bug.
        parked = await service.create_item(
            session,
            user_id,
            name="budget cli",
            learning_goal="argparse and a clean exit code contract",
            next_action="Decide the storage format",
        )
        await service.change_status(session, user_id, parked.id, ItemStatus.ACTIVE)
        await service.change_status(session, user_id, parked.id, ItemStatus.PARKED)

        shipped = await service.create_item(
            session,
            user_id,
            name="dotfiles rewrite",
            learning_goal="Idempotent shell scripts",
            next_action="Symlink the nvim config",
        )
        await service.change_status(session, user_id, shipped.id, ItemStatus.ACTIVE)
        shipped = await service.change_status(
            session, user_id, shipped.id, ItemStatus.SHIPPED
        )
        shipped.shipped_at = now - timedelta(days=2)
        await session.commit()

        # Three active items, filling the cap, with staggered next-action stamps
        # so Today has something to order and one thing to flag as stale.
        stamps = {
            "tracky": now - timedelta(hours=6),
            "raycast extension": now - timedelta(days=3),
            "postgres query tuning": now - timedelta(days=STALE_AFTER_DAYS + 2),
        }
        goals = {
            "tracky": "SQLAlchemy 2.0 typed models and real migrations",
            "raycast extension": "TypeScript without a framework holding my hand",
            "postgres query tuning": "Read EXPLAIN ANALYZE without guessing",
        }
        actions = {
            "tracky": "Wire the review page to the items service",
            "raycast extension": "Handle the empty-search state",
            "postgres query tuning": "Index the commit-shape aggregation",
        }

        for name, stamp in stamps.items():
            item = await service.create_item(
                session,
                user_id,
                name=name,
                learning_goal=goals[name],
                next_action=actions[name],
            )
            item = await service.change_status(
                session, user_id, item.id, ItemStatus.ACTIVE
            )
            item.next_action_set_at = stamp
            await session.commit()

        for idea in ("scrape my kindle highlights", "learn duckdb properly"):
            await service.create_item(session, user_id, name=idea)

    print("Seeded. Start the app and open http://127.0.0.1:8000/")


if __name__ == "__main__":
    asyncio.run(seed())
