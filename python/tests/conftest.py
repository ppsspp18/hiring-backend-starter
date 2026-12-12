from collections.abc import AsyncIterator

import pytest
from app.config import Settings
from app.db import init_schema
from app.main import create_app
from httpx import ASGITransport, AsyncClient


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    settings = Settings.from_env()
    await init_schema(settings)
    app = create_app(settings)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        yield http
