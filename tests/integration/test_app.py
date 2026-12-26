"""Integration tests for application lifespan and root route."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_root_endpoint(async_client: AsyncClient) -> None:
    """Verify GET / returns expected online status payload."""
    response = await async_client.get("/")
    assert response.status_code == 200

    data = response.json()
    assert data["name"] == "interview-assistant"
    assert data["version"] == "0.1.0"
    assert data["status"] == "online"
    assert "docs_url" in data
    assert "health_url" in data
