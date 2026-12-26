"""Development server launcher script."""

import uvicorn

from src.app.config.settings import get_settings


def main() -> None:
    """Run the development server with auto-reload."""
    settings = get_settings()
    print(f"Starting {settings.app_name} on http://{settings.app_host}:{settings.app_port}")
    uvicorn.run(
        "src.app.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.is_development,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
