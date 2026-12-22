"""Tests need a migrated Postgres database: `make up-database migrate test`."""

import pytest
from httpx import ASGITransport, AsyncClient

from src.app import get_app
from src.config.env import Config


@pytest.fixture(scope="session")
def anyio_backend():
    """This fixture sets up asyncio as the async backend."""
    return "asyncio"


@pytest.fixture
async def client(monkeypatch):
    monkeypatch.setattr(Config, "API_KEY", "test-key")
    async with AsyncClient(
        transport=ASGITransport(app=get_app()),
        base_url="http://test",
        headers={"API-KEY": "test-key"},
    ) as client:
        yield client
