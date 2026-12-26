"""NVIDIA Environment & Hardware Diagnostic Script."""

import asyncio

from src.app.observability.diagnostic import run_full_diagnostic


async def main() -> None:
    """Run and format environment diagnostics."""
    print("=" * 70)
    print("  Real-Time AI Interview Preparation System -- Environment Diagnostic")
    print("=" * 70)

    diag = await run_full_diagnostic()
    sys_info = diag["system"]
    gpu_info = diag["gpu"]
    cont_info = diag["containers"]
    cfg = diag["nvidia_config"]
    conn = diag["nvidia_connectivity"]

    print("\n[System]")
    print(f"  Python Version:     {sys_info['python_version']}")
    print(f"  Platform:           {sys_info['platform']}")
    print(f"  Architecture:       {sys_info['architecture']}")

    print("\n[Hardware / GPU]")
    print(f"  NVIDIA GPU Found:   {gpu_info['detected']}")
    if gpu_info["detected"]:
        print(f"  GPU Name:           {gpu_info['gpu_name']}")
        print(f"  Driver Version:     {gpu_info['driver_version']}")
        print(f"  CUDA Version:       {gpu_info['cuda_version']}")
        print(f"  Total VRAM:         {gpu_info['vram_total_mb']} MB")
    else:
        print(f"  Details:            {gpu_info['details']}")

    print("\n[Container & WSL Support]")
    print(f"  Docker Available:   {cont_info['docker_available']}")
    if cont_info["docker_available"]:
        print(f"  Docker Version:     {cont_info['docker_version']}")
    print(f"  WSL Available:      {cont_info['wsl_available']}")

    print("\n[NVIDIA Configuration]")
    print(f"  API Key Configured: {cfg['api_key_configured']}")
    print(f"  Base URL:           {cfg['base_url']}")
    print(f"  LLM Model:          {cfg['llm_model']}")
    print(f"  ASR Model:          {cfg['asr_model']}")
    print(f"  Config Status:      {cfg['status']}")

    print("\n[NVIDIA Connectivity]")
    print(f"  Status:             {conn['status']}")
    print(f"  Reachable:          {conn['reachable']}")
    print(f"  Message:            {conn['message']}")

    print("\n[Deployment Recommendation]")
    print(f"  Path:               {diag['approved_deployment_path']}")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
