"""Smoke tests for application wiring. No database, no network."""

from httpx import AsyncClient

from app.core.templating import templates


async def test_health(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_shared_layout_is_loadable() -> None:
    assert templates.env.get_template("base.html") is not None
