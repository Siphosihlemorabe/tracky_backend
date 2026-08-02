"""Shared test fixtures.

Tests never touch the network, but they do touch a real Postgres: the check
constraints and the ordering behaviour are the things worth testing, and neither
survives being faked. The test database is created once per session, migrated with
`alembic upgrade head` — so every run also proves the migration works on an empty
database — and truncated between tests.
"""

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.deps import get_session
from app.main import create_app

REPO_ROOT = Path(__file__).resolve().parent.parent

_BASE_URL = settings.database_url.rsplit("/", 1)[0]
TEST_DATABASE_URL = f"{_BASE_URL}/tracky_test"
ADMIN_DATABASE_URL = f"{_BASE_URL}/postgres"

#: Every test runs as the single hardcoded user.
USER_ID = 1


async def _recreate_database() -> None:
    engine = create_async_engine(ADMIN_DATABASE_URL, isolation_level="AUTOCOMMIT")
    try:
        async with engine.connect() as conn:
            await conn.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = 'tracky_test' AND pid <> pg_backend_pid()"
                )
            )
            await conn.execute(text("DROP DATABASE IF EXISTS tracky_test"))
            await conn.execute(text("CREATE DATABASE tracky_test"))
    finally:
        await engine.dispose()


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> None:
    """Drop, recreate and migrate the test database once per session."""
    asyncio.run(_recreate_database())

    config = Config(str(REPO_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(REPO_ROOT / "alembic"))
    config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL)
    command.upgrade(config, "head")


@pytest.fixture
async def session(migrated_database: None) -> AsyncIterator[AsyncSession]:
    """A session on a clean database. Truncation happens before, not after, so a
    failed test leaves its rows behind to be inspected."""
    engine = create_async_engine(TEST_DATABASE_URL)
    try:
        async with engine.begin() as conn:
            await conn.execute(text("TRUNCATE item RESTART IDENTITY CASCADE"))
        async with async_sessionmaker(engine, expire_on_commit=False)() as db_session:
            yield db_session
    finally:
        await engine.dispose()


@pytest.fixture
def app(session: AsyncSession) -> FastAPI:
    """The real app, with the request session swapped for the test one."""
    application = create_app()

    async def override_get_session() -> AsyncIterator[AsyncSession]:
        yield session

    application.dependency_overrides[get_session] = override_get_session
    return application


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client
