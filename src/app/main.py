"""Application entry point and FastAPI initialization."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.app.api.router import api_router
from src.app.config.settings import LOCAL_FRONTEND_ORIGINS, Settings, get_settings
from src.app.logging.logger import get_logger, setup_logging

logger = get_logger("app.main")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifecycle manager for startup and shutdown events."""
    settings = get_settings()
    setup_logging(log_level=settings.log_level)

    logger.info(
        "Application started | Environment: %s | Foundation: healthy",
        settings.app_env,
    )
    yield
    logger.info("Application shutting down")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    app_settings = settings or get_settings()

    app = FastAPI(
        title=app_settings.app_name,
        version=app_settings.app_version,
        description="Real-Time AI Interview Preparation System - API Foundation",
        lifespan=lifespan,
    )

    # Attach CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(LOCAL_FRONTEND_ORIGINS),
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Attach router
    app.include_router(api_router)

    @app.get("/", tags=["Root"])
    async def root() -> dict[str, Any]:
        """Root status endpoint."""
        return {
            "name": app_settings.app_name,
            "version": app_settings.app_version,
            "environment": app_settings.app_env,
            "status": "online",
            "docs_url": "/docs",
            "health_url": "/health",
        }

    return app


app = create_app()


if __name__ == "__main__":
    current_settings = get_settings()
    uvicorn.run(
        "src.app.main:app",
        host=current_settings.app_host,
        port=current_settings.app_port,
        reload=current_settings.is_development,
    )
