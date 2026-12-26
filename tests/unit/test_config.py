"""Unit tests for configuration management."""

from src.app.config.settings import Settings, get_settings


def test_default_settings() -> None:
    """Verify default configuration values."""
    settings = Settings()
    assert settings.app_name == "interview-assistant"
    assert settings.app_version == "0.1.0"
    assert settings.app_env in ["development", "production", "test"]
    assert settings.log_level in ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
    assert settings.app_port == 8000


def test_environment_flags() -> None:
    """Verify is_development, is_production, and is_test helper properties."""
    dev_settings = Settings(APP_ENV="development")
    assert dev_settings.is_development is True
    assert dev_settings.is_production is False
    assert dev_settings.is_test is False

    prod_settings = Settings(APP_ENV="production")
    assert prod_settings.is_development is False
    assert prod_settings.is_production is True
    assert prod_settings.is_test is False

    test_settings = Settings(APP_ENV="test")
    assert test_settings.is_development is False
    assert test_settings.is_production is False
    assert test_settings.is_test is True


def test_service_status_unconfigured() -> None:
    """Verify service status reporting when keys are not set."""
    settings = Settings(NVIDIA_API_KEY=None, EXA_API_KEY=None)
    status = settings.get_service_status()
    assert status["nvidia_api"] == "not_configured"
    assert status["search_api"] == "not_configured"


def test_service_status_configured() -> None:
    """Verify service status reporting when keys are present."""
    settings = Settings(
        NVIDIA_API_KEY="test-nv-key",
        EXA_API_KEY="test-exa-key",
    )
    status = settings.get_service_status()
    assert status["nvidia_api"] == "configured"
    assert status["search_api"] == "configured"


def test_get_settings_cached() -> None:
    """Verify get_settings returns a valid Settings instance."""
    s1 = get_settings()
    s2 = get_settings()
    assert isinstance(s1, Settings)
    assert s1 is s2
