"""All-in-one launcher for DIDI MADAT KARO MERI Floating Stealth HUD.

1. Automatically starts FastAPI backend (port 8000) if not running.
2. Automatically starts Vite frontend (port 3000) if not running.
3. Waits for services to become healthy.
4. Launches the native transparent, borderless, floating PyWebView HUD.
"""

import os
import socket
import subprocess
import sys
import time
import urllib.request


def is_port_open(port: int, host: str = "127.0.0.1") -> bool:
    """Check if a local TCP port is already listening."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((host, port)) == 0


def wait_for_url(url: str, timeout: int = 15) -> bool:
    """Poll a URL until it responds with HTTP 200/OK."""
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(url, timeout=1) as resp:
                if resp.status in (200, 304):
                    return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def main():
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    venv_py = os.path.join(project_root, ".venv", "Scripts", "python.exe")
    if not os.path.exists(venv_py):
        venv_py = sys.executable

    print("=" * 65, flush=True)
    print("  DIDI MADAT KARO MERI • ALL-IN-ONE STEALTH HUD LAUNCHER", flush=True)
    print("=" * 65, flush=True)

    # 1. Start Backend if not already running
    if not is_port_open(8000):
        print("• Starting FastAPI Backend on port 8000...", flush=True)
        backend_proc = subprocess.Popen(
            [venv_py, "-m", "uvicorn", "src.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"],
            cwd=project_root,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
    else:
        print("• Backend already running on port 8000 (OK)", flush=True)

    # 2. Start Frontend if not already running
    if not is_port_open(3000):
        print("• Starting Vite Frontend on port 3000...", flush=True)
        frontend_dir = os.path.join(project_root, "frontend")
        frontend_proc = subprocess.Popen(
            ["npm.cmd" if sys.platform == "win32" else "npm", "run", "dev"],
            cwd=frontend_dir,
            shell=True,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
    else:
        print("• Frontend already running on port 3000 (OK)", flush=True)

    # 3. Wait for servers to become ready
    print("• Waiting for system services to initialize...", flush=True)
    backend_ok = wait_for_url("http://localhost:8000/health", timeout=12)
    frontend_ok = wait_for_url("http://localhost:3000", timeout=12)

    if not backend_ok or not frontend_ok:
        print(f"Warning: Health check state -> Backend: {backend_ok}, Frontend: {frontend_ok}", flush=True)
    else:
        print("• All services healthy and online! Launching Transparent HUD...", flush=True)

    # 4. Launch the PyWebView frameless stealth window
    sys.path.insert(0, project_root)
    from scripts.run_stealth_overlay import main as launch_hud

    launch_hud()


if __name__ == "__main__":
    main()
