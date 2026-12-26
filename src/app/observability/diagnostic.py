"""Environment and NVIDIA platform diagnostics."""

import os
import platform
import shutil
import subprocess
import sys
from typing import Any

import httpx

from src.app.config.settings import get_settings
from src.app.logging.logger import get_logger

logger = get_logger("app.observability.diagnostic")


def get_system_info() -> dict[str, Any]:
    """Inspect core runtime system information."""
    return {
        "python_version": sys.version.split()[0],
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "os_name": os.name,
        "architecture": platform.machine(),
    }


def get_gpu_info() -> dict[str, Any]:
    """Safely detect NVIDIA GPU and driver details via nvidia-smi without modifying system state."""
    nvidia_smi = shutil.which("nvidia-smi")
    if not nvidia_smi:
        return {
            "detected": False,
            "gpu_name": None,
            "driver_version": None,
            "cuda_version": None,
            "vram_total_mb": None,
            "details": "nvidia-smi utility not found on system PATH",
        }

    try:
        # Query GPU name, driver version, memory total using standard nvidia-smi query flags
        cmd = [
            nvidia_smi,
            "--query-gpu=name,driver_version,memory.total",
            "--format=csv,noheader,nounits",
        ]
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )

        if result.returncode != 0 or not result.stdout.strip():
            return {
                "detected": False,
                "gpu_name": None,
                "driver_version": None,
                "cuda_version": None,
                "vram_total_mb": None,
                "details": result.stderr.strip() or "Failed to query GPU via nvidia-smi",
            }

        lines = result.stdout.strip().splitlines()
        first_gpu = lines[0].split(",")
        name = first_gpu[0].strip() if len(first_gpu) > 0 else "Unknown"
        driver = first_gpu[1].strip() if len(first_gpu) > 1 else "Unknown"
        vram = (
            int(first_gpu[2].strip())
            if len(first_gpu) > 2 and first_gpu[2].strip().isdigit()
            else None
        )

        # Also grab CUDA driver version from general output
        smi_general = subprocess.run(
            [nvidia_smi],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        cuda_version = None
        for token in smi_general.stdout.split():
            if token.startswith("CUDA Version:"):
                pass
        if "CUDA Version:" in smi_general.stdout:
            parts = smi_general.stdout.split("CUDA Version:")
            if len(parts) > 1:
                cuda_version = parts[1].split()[0].replace("|", "").strip()

        return {
            "detected": True,
            "gpu_name": name,
            "driver_version": driver,
            "cuda_version": cuda_version,
            "vram_total_mb": vram,
            "details": f"Found {len(lines)} GPU device(s)",
        }
    except Exception as exc:
        logger.warning("GPU detection encountered an error: %s", exc)
        return {
            "detected": False,
            "gpu_name": None,
            "driver_version": None,
            "cuda_version": None,
            "vram_total_mb": None,
            "details": f"Detection error: {exc}",
        }


def get_container_info() -> dict[str, Any]:
    """Inspect availability of Docker and WSL for local containerized deployment."""
    docker_bin = shutil.which("docker")
    docker_available = False
    docker_version = None

    if docker_bin:
        try:
            res = subprocess.run(
                [docker_bin, "--version"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if res.returncode == 0:
                docker_available = True
                docker_version = res.stdout.strip()
        except Exception:
            docker_available = False

    wsl_bin = shutil.which("wsl")
    wsl_available = bool(wsl_bin)

    return {
        "docker_available": docker_available,
        "docker_version": docker_version,
        "wsl_available": wsl_available,
    }


def get_nvidia_config_status() -> dict[str, Any]:
    """Inspect environment configuration status for NVIDIA services without exposing secrets."""
    settings = get_settings()
    has_key = bool(settings.nvidia_api_key and settings.nvidia_api_key.strip())

    return {
        "api_key_configured": has_key,
        "base_url": settings.nvidia_base_url,
        "llm_model": settings.nvidia_llm_model,
        "asr_model": settings.nvidia_asr_model or "default",
        "status": "CONFIGURED" if has_key else "NOT_CONFIGURED",
    }


async def check_nvidia_connectivity(
    timeout_seconds: float = 5.0,
) -> dict[str, Any]:
    """Perform a lightweight, safe connectivity check to the NVIDIA API if credentials are provided."""
    settings = get_settings()
    if not settings.nvidia_api_key or not settings.nvidia_api_key.strip():
        return {
            "status": "NOT_CONFIGURED",
            "message": "NVIDIA_API_KEY environment variable is not set",
            "reachable": False,
            "http_status": None,
        }

    # Query the /models endpoint with GET (lightweight metadata query, no inference)
    url = f"{settings.nvidia_base_url.rstrip('/')}/models"
    headers = {
        "Authorization": f"Bearer {settings.nvidia_api_key}",
        "Accept": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code == 200:
                return {
                    "status": "CONNECTED",
                    "message": "Successfully connected to NVIDIA API",
                    "reachable": True,
                    "http_status": resp.status_code,
                }
            if resp.status_code in (401, 403):
                return {
                    "status": "AUTHENTICATION_FAILED",
                    "message": "NVIDIA API rejected credentials (401/403)",
                    "reachable": True,
                    "http_status": resp.status_code,
                }
            return {
                "status": "UNEXPECTED_RESPONSE",
                "message": f"NVIDIA API returned HTTP {resp.status_code}",
                "reachable": True,
                "http_status": resp.status_code,
            }
    except httpx.RequestError as exc:
        return {
            "status": "NETWORK_ERROR",
            "message": f"Network error contacting NVIDIA endpoint: {type(exc).__name__}",
            "reachable": False,
            "http_status": None,
        }


async def run_full_diagnostic() -> dict[str, Any]:
    """Run full environment and NVIDIA readiness diagnostic."""
    sys_info = get_system_info()
    gpu_info = get_gpu_info()
    container_info = get_container_info()
    cfg_status = get_nvidia_config_status()
    connectivity = await check_nvidia_connectivity()

    return {
        "system": sys_info,
        "gpu": gpu_info,
        "containers": container_info,
        "nvidia_config": cfg_status,
        "nvidia_connectivity": connectivity,
        "approved_deployment_path": (
            "NVIDIA-Hosted NIM Cloud Inference"
            if not gpu_info["detected"] or (gpu_info.get("vram_total_mb") or 0) < 16000
            else "Hybrid (Local GPU + NVIDIA Cloud)"
        ),
    }
