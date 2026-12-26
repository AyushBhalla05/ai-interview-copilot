"""Unit tests for environment and NVIDIA diagnostics."""

from unittest.mock import AsyncMock, patch

import httpx
import pytest

from src.app.config.settings import Settings
from src.app.observability.diagnostic import (
    check_nvidia_connectivity,
    get_container_info,
    get_gpu_info,
    get_nvidia_config_status,
    get_system_info,
    run_full_diagnostic,
)


def test_get_system_info() -> None:
    """Verify system info structure and contents."""
    info = get_system_info()
    assert "python_version" in info
    assert "platform" in info
    assert "architecture" in info
    assert info["python_version"].startswith("3.")


def test_get_gpu_info() -> None:
    """Verify GPU detection returns consistent schema."""
    info = get_gpu_info()
    assert "detected" in info
    assert isinstance(info["detected"], bool)
    assert "gpu_name" in info
    assert "driver_version" in info
    assert "cuda_version" in info
    assert "vram_total_mb" in info


def test_get_container_info() -> None:
    """Verify container inspection structure."""
    info = get_container_info()
    assert "docker_available" in info
    assert isinstance(info["docker_available"], bool)
    assert "wsl_available" in info
    assert isinstance(info["wsl_available"], bool)


def test_get_nvidia_config_status_unconfigured(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify config status when NVIDIA_API_KEY is unset."""
    with patch("src.app.observability.diagnostic.get_settings") as mock_settings:
        mock_settings.return_value = Settings(NVIDIA_API_KEY=None)
        status = get_nvidia_config_status()
        assert status["api_key_configured"] is False
        assert status["status"] == "NOT_CONFIGURED"


def test_get_nvidia_config_status_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify config status when NVIDIA_API_KEY is present without leaking it."""
    with patch("src.app.observability.diagnostic.get_settings") as mock_settings:
        mock_settings.return_value = Settings(NVIDIA_API_KEY="secret-nv-key")
        status = get_nvidia_config_status()
        assert status["api_key_configured"] is True
        assert status["status"] == "CONFIGURED"
        assert "secret-nv-key" not in str(status)


@pytest.mark.asyncio
async def test_check_nvidia_connectivity_not_configured() -> None:
    """Verify connectivity check returns NOT_CONFIGURED when API key is missing."""
    with patch("src.app.observability.diagnostic.get_settings") as mock_settings:
        mock_settings.return_value = Settings(NVIDIA_API_KEY=None)
        res = await check_nvidia_connectivity()
        assert res["status"] == "NOT_CONFIGURED"
        assert res["reachable"] is False


@pytest.mark.asyncio
async def test_check_nvidia_connectivity_success() -> None:
    """Verify connectivity check returns CONNECTED upon HTTP 200."""
    with patch("src.app.observability.diagnostic.get_settings") as mock_settings:
        mock_settings.return_value = Settings(NVIDIA_API_KEY="valid-key")
        mock_resp = AsyncMock(status_code=200)

        with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = mock_resp
            res = await check_nvidia_connectivity()
            assert res["status"] == "CONNECTED"
            assert res["reachable"] is True


@pytest.mark.asyncio
async def test_check_nvidia_connectivity_auth_failed() -> None:
    """Verify connectivity check returns AUTHENTICATION_FAILED upon HTTP 401."""
    with patch("src.app.observability.diagnostic.get_settings") as mock_settings:
        mock_settings.return_value = Settings(NVIDIA_API_KEY="invalid-key")
        mock_resp = AsyncMock(status_code=401)

        with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = mock_resp
            res = await check_nvidia_connectivity()
            assert res["status"] == "AUTHENTICATION_FAILED"
            assert res["reachable"] is True


@pytest.mark.asyncio
async def test_check_nvidia_connectivity_network_error() -> None:
    """Verify connectivity check gracefully handles network failure."""
    with patch("src.app.observability.diagnostic.get_settings") as mock_settings:
        mock_settings.return_value = Settings(NVIDIA_API_KEY="valid-key")

        with patch("httpx.AsyncClient.get", side_effect=httpx.ConnectError("Connection refused")):
            res = await check_nvidia_connectivity()
            assert res["status"] == "NETWORK_ERROR"
            assert res["reachable"] is False


@pytest.mark.asyncio
async def test_run_full_diagnostic() -> None:
    """Verify full diagnostic output aggregates all diagnostic domains."""
    res = await run_full_diagnostic()
    assert "system" in res
    assert "gpu" in res
    assert "containers" in res
    assert "nvidia_config" in res
    assert "nvidia_connectivity" in res
    assert "approved_deployment_path" in res
