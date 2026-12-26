"""Shared pytest fixtures."""

from collections.abc import AsyncGenerator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from src.app.config.settings import Settings, get_settings
from src.app.main import create_app


@pytest.fixture
def test_settings() -> Settings:
    """Provide isolated test settings."""
    return Settings(
        APP_ENV="test",
        LOG_LEVEL="DEBUG",
        APP_HOST="127.0.0.1",
        APP_PORT=8000,
    )


@pytest.fixture
def test_app(test_settings: Settings) -> FastAPI:
    """Provide FastAPI test application instance."""
    app = create_app(settings=test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    return app


@pytest.fixture
async def async_client(test_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    """Provide async HTTP client for API testing."""
    async with AsyncClient(
        transport=ASGITransport(app=test_app),
        base_url="http://testserver",
    ) as client:
        yield client
