"""Endpoint to launch the OS-level transparent overlay window."""

import os
import subprocess
import sys
from typing import Any
from fastapi import APIRouter

from src.app.logging.logger import get_logger

logger = get_logger("app.stealth")
router = APIRouter(prefix="/api/stealth", tags=["Stealth Overlay"])


from pydantic import BaseModel

class LaunchOverlayRequest(BaseModel):
    role: str = ""


@router.post("/launch")
async def launch_stealth_overlay(payload: LaunchOverlayRequest | None = None) -> dict[str, Any]:
    """Launch the PyWebView transparent always-on-top window."""
    try:
        project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
        script_path = os.path.join(project_root, "run_stealth_window.py")
        log_file = os.path.join(project_root, "stealth_window.log")

        # Prioritize virtual environment pythonw/python if present
        venv_pythonw = os.path.join(project_root, ".venv", "Scripts", "pythonw.exe")
        venv_python = os.path.join(project_root, ".venv", "Scripts", "python.exe")
        python_exe = sys.executable
        pythonw_candidate = os.path.join(os.path.dirname(python_exe), "pythonw.exe")

        if os.path.exists(venv_pythonw):
            target_py = venv_pythonw
        elif os.path.exists(venv_python):
            target_py = venv_python
        elif os.path.exists(pythonw_candidate):
            target_py = pythonw_candidate
        else:
            target_py = python_exe

        creationflags = 0
        if sys.platform == "win32":
            creationflags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)

        cmd = [target_py, script_path]
        if payload and payload.role:
            cmd.extend(["--role", payload.role])

        out_f = open(log_file, "a", encoding="utf-8")
        proc = subprocess.Popen(
            cmd,
            cwd=project_root,
            creationflags=creationflags,
            stdout=out_f,
            stderr=out_f,
            close_fds=(sys.platform != "win32"),
        )
        logger.info("Launched stealth overlay window with PID: %s", proc.pid)
        return {
            "status": "success",
            "message": "Transparent Stealth Overlay Window launched successfully!",
            "pid": proc.pid,
        }
    except Exception as exc:
        logger.error("Failed to launch stealth overlay: %s", exc)
        return {
            "status": "error",
            "message": str(exc),
        }
