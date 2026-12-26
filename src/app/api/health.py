"""Health check endpoint for application validation."""

from typing import Any

from fastapi import APIRouter, status
from pydantic import BaseModel

from src.app.config.settings import get_settings

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    """Health status response model."""

    status: str
    app: str
    version: str
    environment: str
    foundation: str
    services: dict[str, str]


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Application Health Check",
)
async def get_health() -> dict[str, Any]:
    """Return application foundation health status.

    Verifies the application process is running and configuration is loaded.
    Does not require external services to be connected in Step 1.
    """
    settings = get_settings()
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
        "foundation": "healthy",
        "services": settings.get_service_status(),
    }
