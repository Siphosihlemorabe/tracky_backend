"""Route wiring. The rules are tested against the service; these only prove the
app starts, the pages render, and rejections surface as pages rather than
tracebacks."""

from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rules import (
    MAX_ACTIVE_ITEMS,
    STALE_AFTER_DAYS,
    TOO_MANY_ACTIVE_MESSAGE,
)
from app.core.templating import templates
from app.features.items import service
from app.features.items.models import ItemStatus
from tests.factories import USER_ID, make_active, make_idea


async def test_health(client: AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_shared_layout_is_loadable() -> None:
    assert templates.env.get_template("base.html") is not None


async def test_root_renders_the_today_view_with_seeded_data(
    client: AsyncClient, session: AsyncSession
) -> None:
    now = datetime.now(UTC)
    await make_active(session, "newer thing", next_action_set_at=now - timedelta(days=1))
    await make_active(session, "older thing", next_action_set_at=now - timedelta(days=5))

    response = await client.get("/")

    assert response.status_code == 200
    assert "Today" in response.text
    assert "older thing" in response.text
    assert "newer thing" in response.text
    # The Today ordering rule, visible in the rendered page.
    assert response.text.index("older thing") < response.text.index("newer thing")


async def test_root_flags_a_stale_item(
    client: AsyncClient, session: AsyncSession
) -> None:
    now = datetime.now(UTC)
    await make_active(
        session, "gone quiet", next_action_set_at=now - timedelta(days=STALE_AFTER_DAYS)
    )

    response = await client.get("/")

    assert "badge-stale" in response.text


async def test_today_is_the_same_page_as_root(
    client: AsyncClient, session: AsyncSession
) -> None:
    await make_active(session, "in flight")

    assert (await client.get("/today")).text == (await client.get("/")).text


async def test_items_page_lists_every_status(
    client: AsyncClient, session: AsyncSession
) -> None:
    await make_idea(session, "an idea")
    await make_active(session, "an active one")

    response = await client.get("/items")

    assert response.status_code == 200
    assert "an idea" in response.text
    assert "an active one" in response.text


async def test_detail_page_renders(
    client: AsyncClient, session: AsyncSession
) -> None:
    item = await make_active(session, "the thing")

    response = await client.get(f"/items/{item.id}")

    assert response.status_code == 200
    assert "the thing" in response.text


async def test_review_page_renders(
    client: AsyncClient, session: AsyncSession
) -> None:
    await make_active(session, "in flight")

    response = await client.get("/review")

    assert response.status_code == 200
    assert "Weekly review" in response.text


async def test_creating_an_item_through_the_form(
    client: AsyncClient, session: AsyncSession
) -> None:
    response = await client.post("/items", data={"name": "from the form"})

    assert response.status_code == 303
    assert [item.name for item in await service.list_items(session, USER_ID)] == [
        "from the form"
    ]


async def test_setting_a_next_action_through_the_form(
    client: AsyncClient, session: AsyncSession
) -> None:
    item = await make_active(session)

    response = await client.post(
        f"/items/{item.id}/next-action", data={"next_action": "the new one"}
    )

    assert response.status_code == 303
    refreshed = await service.get_item(session, USER_ID, item.id)
    assert refreshed.next_action == "the new one"


async def test_an_htmx_post_asks_the_page_to_refresh(
    client: AsyncClient, session: AsyncSession
) -> None:
    item = await make_active(session)

    response = await client.post(
        f"/items/{item.id}/next-action",
        data={"next_action": "swapped in place"},
        headers={"HX-Request": "true"},
    )

    assert response.status_code == 204
    assert response.headers["HX-Refresh"] == "true"


async def test_a_rejected_transition_renders_a_page_not_a_traceback(
    client: AsyncClient, session: AsyncSession
) -> None:
    item = await make_idea(session)

    response = await client.post(
        f"/items/{item.id}/status", data={"status": ItemStatus.SHIPPED.value}
    )

    assert response.status_code == 400
    assert "cannot become shipped" in response.text


async def test_a_missing_item_renders_a_404_page(client: AsyncClient) -> None:
    response = await client.get("/items/9999")

    assert response.status_code == 404
    assert "Not allowed" in response.text


async def test_a_rejection_reaches_the_htmx_caller(
    client: AsyncClient, session: AsyncSession
) -> None:
    """The rule htmx would otherwise swallow: a 4xx is not swapped into the
    element that posted it, so the response has to retarget the banner."""
    for index in range(MAX_ACTIVE_ITEMS):
        await make_active(session, f"active {index}")
    fourth = await make_idea(session, "the fourth")

    response = await client.post(
        f"/items/{fourth.id}/status",
        data={"status": ItemStatus.ACTIVE.value},
        headers={"HX-Request": "true"},
    )

    assert response.status_code == 400
    assert response.headers["HX-Retarget"] == "#flash"
    assert response.headers["HX-Reswap"] == "innerHTML"
    assert TOO_MANY_ACTIVE_MESSAGE in response.text
    # A fragment, not a whole page swapped into the banner.
    assert "<html" not in response.text
    refreshed = await service.get_item(session, USER_ID, fourth.id)
    assert refreshed.status == ItemStatus.IDEA


async def test_a_missing_item_retargets_for_htmx_too(client: AsyncClient) -> None:
    response = await client.post(
        "/items/9999/next-action",
        data={"next_action": "anything"},
        headers={"HX-Request": "true"},
    )

    assert response.status_code == 404
    assert response.headers["HX-Retarget"] == "#flash"


async def test_a_rejection_without_htmx_still_renders_the_full_page(
    client: AsyncClient, session: AsyncSession
) -> None:
    """Pins the other branch: with JavaScript off the message still arrives."""
    item = await make_idea(session)

    response = await client.post(
        f"/items/{item.id}/status", data={"status": ItemStatus.SHIPPED.value}
    )

    assert response.status_code == 400
    assert "HX-Retarget" not in response.headers
    assert "<html" in response.text
    assert "cannot become shipped" in response.text


async def test_items_page_filters_by_status(
    client: AsyncClient, session: AsyncSession
) -> None:
    await make_idea(session, "an idea")
    await make_active(session, "an active one")

    response = await client.get("/items", params={"status": ItemStatus.ACTIVE.value})

    assert response.status_code == 200
    assert "an active one" in response.text
    assert "an idea" not in response.text


async def test_items_page_rejects_an_unknown_status(client: AsyncClient) -> None:
    response = await client.get("/items", params={"status": "nonsense"})

    assert response.status_code == 422
