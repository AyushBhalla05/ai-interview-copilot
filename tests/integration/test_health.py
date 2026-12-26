"""Integration tests for the health endpoint."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_endpoint(async_client: AsyncClient) -> None:
    """Verify /health endpoint returns HTTP 200 and valid health payload."""
    response = await async_client.get("/health")
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "ok"
    assert data["app"] == "interview-assistant"
    assert data["version"] == "0.1.0"
    assert data["foundation"] == "healthy"
    assert "services" in data
    assert isinstance(data["services"], dict)
