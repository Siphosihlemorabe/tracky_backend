"""Every domain rule that belongs to items, asserted against the service layer.

Each test names the row of the CLAUDE.md domain rules table it covers.
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rules import MAX_ACTIVE_ITEMS, STALE_AFTER_DAYS, TOO_MANY_ACTIVE_MESSAGE
from app.features.items import service
from app.features.items.models import ItemStatus
from tests.factories import USER_ID, make_active, make_idea

OTHER_USER_ID = 2


# --- creation ------------------------------------------------------------


async def test_create_item_starts_as_idea(session: AsyncSession) -> None:
    item = await service.create_item(session, USER_ID, name="tracky")

    assert item.status == ItemStatus.IDEA
    assert item.user_id == USER_ID
    assert item.next_action_set_at is None
    assert item.shipped_at is None


async def test_create_item_rejects_a_blank_name(session: AsyncSession) -> None:
    with pytest.raises(service.InvalidItemName):
        await service.create_item(session, USER_ID, name="   ")


async def test_create_item_trims_whitespace(session: AsyncSession) -> None:
    item = await service.create_item(
        session, USER_ID, name="  tracky  ", learning_goal="  sql  "
    )

    assert item.name == "tracky"
    assert item.learning_goal == "sql"


async def test_setting_next_action_stamps_the_time(session: AsyncSession) -> None:
    item = await service.create_item(session, USER_ID, name="tracky")

    before = datetime.now(UTC)
    item = await service.set_next_action(session, USER_ID, item.id, "write the spec")

    assert item.next_action == "write the spec"
    assert item.next_action_set_at is not None
    assert item.next_action_set_at >= before


async def test_resetting_the_same_next_action_restamps_it(
    session: AsyncSession,
) -> None:
    """Saying "still this" is a deliberate act; it resets the staleness clock."""
    stale_stamp = datetime.now(UTC) - timedelta(days=30)
    item = await make_active(session, next_action_set_at=stale_stamp)

    item = await service.set_next_action(session, USER_ID, item.id, item.next_action)

    assert item.next_action_set_at is not None
    assert item.next_action_set_at > stale_stamp


# --- rule: maximum active items is 3, a fourth is rejected ---------------


async def test_a_fourth_active_item_is_rejected(session: AsyncSession) -> None:
    for index in range(MAX_ACTIVE_ITEMS):
        await make_active(session, f"active {index}")
    fourth = await make_idea(session, "the fourth")

    with pytest.raises(service.TooManyActiveItems) as excinfo:
        await service.change_status(session, USER_ID, fourth.id, ItemStatus.ACTIVE)

    assert str(excinfo.value) == TOO_MANY_ACTIVE_MESSAGE
    assert fourth.status == ItemStatus.IDEA


async def test_the_cap_counts_only_this_users_items(session: AsyncSession) -> None:
    for index in range(MAX_ACTIVE_ITEMS):
        await make_active(session, f"theirs {index}", user_id=OTHER_USER_ID)
    mine = await make_idea(session, "mine")

    mine = await service.change_status(session, USER_ID, mine.id, ItemStatus.ACTIVE)

    assert mine.status == ItemStatus.ACTIVE


async def test_reactivating_a_parked_item_fits_within_the_cap(
    session: AsyncSession,
) -> None:
    """The item being transitioned must not count itself out of a free slot."""
    parked = await make_active(session, "parked one")
    await service.change_status(session, USER_ID, parked.id, ItemStatus.PARKED)
    for index in range(MAX_ACTIVE_ITEMS - 1):
        await make_active(session, f"active {index}")

    parked = await service.change_status(session, USER_ID, parked.id, ItemStatus.ACTIVE)

    assert parked.status == ItemStatus.ACTIVE


# --- rule: may not become active without a non-empty learning_goal -------


async def test_cannot_activate_without_a_learning_goal(session: AsyncSession) -> None:
    item = await service.create_item(
        session, USER_ID, name="tracky", next_action="write the spec"
    )

    with pytest.raises(service.MissingLearningGoal):
        await service.change_status(session, USER_ID, item.id, ItemStatus.ACTIVE)


async def test_a_whitespace_learning_goal_does_not_count(
    session: AsyncSession,
) -> None:
    item = await service.create_item(
        session, USER_ID, name="tracky", learning_goal="   ", next_action="spec"
    )

    with pytest.raises(service.MissingLearningGoal):
        await service.change_status(session, USER_ID, item.id, ItemStatus.ACTIVE)


async def test_cannot_clear_the_learning_goal_of_an_active_item(
    session: AsyncSession,
) -> None:
    item = await make_active(session)

    with pytest.raises(service.MissingLearningGoal):
        await service.set_learning_goal(session, USER_ID, item.id, "")


# --- rule: an active item must have a non-empty next_action --------------


async def test_cannot_activate_without_a_next_action(session: AsyncSession) -> None:
    item = await service.create_item(
        session, USER_ID, name="tracky", learning_goal="sql"
    )

    with pytest.raises(service.MissingNextAction):
        await service.change_status(session, USER_ID, item.id, ItemStatus.ACTIVE)


async def test_cannot_clear_the_next_action_of_an_active_item(
    session: AsyncSession,
) -> None:
    item = await make_active(session)

    with pytest.raises(service.MissingNextAction):
        await service.set_next_action(session, USER_ID, item.id, "  ")


async def test_the_database_refuses_an_active_item_without_a_next_action(
    session: AsyncSession,
) -> None:
    """The check constraint is a backstop, not the enforcement point — but it is
    there, so a bug in the service cannot write the state."""
    with pytest.raises(IntegrityError):
        await session.execute(
            text(
                "INSERT INTO item (user_id, name, status, learning_goal) "
                "VALUES (:user_id, 'smuggled', 'active', 'sql')"
            ),
            {"user_id": USER_ID},
        )
    await session.rollback()


# --- rule: stale is 7 days since next_action_set_at ----------------------


async def test_an_item_is_stale_at_exactly_the_threshold(
    session: AsyncSession,
) -> None:
    now = datetime.now(UTC)
    item = await make_active(
        session, next_action_set_at=now - timedelta(days=STALE_AFTER_DAYS)
    )

    assert service.is_stale(item, now=now) is True


async def test_an_item_just_under_the_threshold_is_not_stale(
    session: AsyncSession,
) -> None:
    now = datetime.now(UTC)
    item = await make_active(
        session,
        next_action_set_at=now - timedelta(days=STALE_AFTER_DAYS) + timedelta(hours=1),
    )

    assert service.is_stale(item, now=now) is False


async def test_today_flags_the_stale_items(session: AsyncSession) -> None:
    now = datetime.now(UTC)
    await make_active(session, "fresh", next_action_set_at=now - timedelta(days=1))
    await make_active(
        session, "stale", next_action_set_at=now - timedelta(days=STALE_AFTER_DAYS + 3)
    )

    entries = {entry.item.name: entry.is_stale for entry in await service.today(session, USER_ID, now=now)}

    assert entries == {"stale": True, "fresh": False}


# --- rule: Today ordering is oldest next_action_set_at first -------------


async def test_today_orders_oldest_next_action_first(session: AsyncSession) -> None:
    now = datetime.now(UTC)
    await make_active(session, "middle", next_action_set_at=now - timedelta(days=3))
    await make_active(session, "oldest", next_action_set_at=now - timedelta(days=9))
    await make_active(session, "newest", next_action_set_at=now - timedelta(hours=2))

    names = [entry.item.name for entry in await service.today(session, USER_ID, now=now)]

    assert names == ["oldest", "middle", "newest"]


async def test_today_shows_only_this_users_active_items(
    session: AsyncSession,
) -> None:
    await make_active(session, "mine")
    await make_active(session, "theirs", user_id=OTHER_USER_ID)
    idea = await make_idea(session, "not started")
    parked = await make_active(session, "parked")
    await service.change_status(session, USER_ID, parked.id, ItemStatus.PARKED)

    names = [entry.item.name for entry in await service.today(session, USER_ID)]

    assert names == ["mine"]
    assert idea.status == ItemStatus.IDEA


# --- status transitions --------------------------------------------------


async def test_idea_cannot_be_shipped_directly(session: AsyncSession) -> None:
    item = await make_idea(session)

    with pytest.raises(service.InvalidTransition):
        await service.change_status(session, USER_ID, item.id, ItemStatus.SHIPPED)


async def test_parked_cannot_be_shipped_without_unparking(
    session: AsyncSession,
) -> None:
    item = await make_active(session)
    await service.change_status(session, USER_ID, item.id, ItemStatus.PARKED)

    with pytest.raises(service.InvalidTransition):
        await service.change_status(session, USER_ID, item.id, ItemStatus.SHIPPED)


async def test_active_and_parked_round_trip(session: AsyncSession) -> None:
    item = await make_active(session)

    item = await service.change_status(session, USER_ID, item.id, ItemStatus.PARKED)
    assert item.status == ItemStatus.PARKED
    assert item.next_action, "parking keeps context for unparking"

    item = await service.change_status(session, USER_ID, item.id, ItemStatus.ACTIVE)
    assert item.status == ItemStatus.ACTIVE


async def test_shipping_stamps_shipped_at_and_clears_the_next_action(
    session: AsyncSession,
) -> None:
    item = await make_active(session)

    item = await service.change_status(session, USER_ID, item.id, ItemStatus.SHIPPED)

    assert item.status == ItemStatus.SHIPPED
    assert item.shipped_at is not None
    assert item.next_action is None
    assert item.next_action_set_at is None


@pytest.mark.parametrize(
    "target",
    [ItemStatus.IDEA, ItemStatus.ACTIVE, ItemStatus.PARKED],
)
async def test_nothing_leaves_shipped_except_archived(
    session: AsyncSession, target: ItemStatus
) -> None:
    item = await make_active(session)
    await service.change_status(session, USER_ID, item.id, ItemStatus.SHIPPED)

    with pytest.raises(service.InvalidTransition):
        await service.change_status(session, USER_ID, item.id, target)


async def test_shipped_can_be_archived(session: AsyncSession) -> None:
    item = await make_active(session)
    await service.change_status(session, USER_ID, item.id, ItemStatus.SHIPPED)

    item = await service.change_status(session, USER_ID, item.id, ItemStatus.ARCHIVED)

    assert item.status == ItemStatus.ARCHIVED


@pytest.mark.parametrize(
    "start",
    [ItemStatus.IDEA, ItemStatus.ACTIVE, ItemStatus.PARKED, ItemStatus.SHIPPED],
)
async def test_anything_can_be_archived(
    session: AsyncSession, start: ItemStatus
) -> None:
    item = await make_idea(session)
    if start is not ItemStatus.IDEA:
        await service.change_status(session, USER_ID, item.id, ItemStatus.ACTIVE)
    if start in (ItemStatus.PARKED, ItemStatus.SHIPPED):
        await service.change_status(session, USER_ID, item.id, start)

    item = await service.change_status(session, USER_ID, item.id, ItemStatus.ARCHIVED)

    assert item.status == ItemStatus.ARCHIVED


async def test_archived_is_terminal(session: AsyncSession) -> None:
    item = await make_idea(session)
    await service.change_status(session, USER_ID, item.id, ItemStatus.ARCHIVED)

    with pytest.raises(service.InvalidTransition):
        await service.change_status(session, USER_ID, item.id, ItemStatus.ACTIVE)


async def test_transition_to_the_current_status_is_rejected(
    session: AsyncSession,
) -> None:
    """Almost always a double submit. See NOTES.md."""
    item = await make_active(session)

    with pytest.raises(service.InvalidTransition):
        await service.change_status(session, USER_ID, item.id, ItemStatus.ACTIVE)


# --- ownership -----------------------------------------------------------


async def test_another_users_item_is_not_found(session: AsyncSession) -> None:
    theirs = await make_idea(session, "theirs", user_id=OTHER_USER_ID)

    with pytest.raises(service.ItemNotFound):
        await service.get_item(session, USER_ID, theirs.id)


async def test_a_missing_item_is_not_found(session: AsyncSession) -> None:
    with pytest.raises(service.ItemNotFound):
        await service.get_item(session, USER_ID, 9999)
