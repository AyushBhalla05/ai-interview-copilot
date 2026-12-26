"""Launch DIDI MADAT KARO MERI in a ParakeetAI-style Frameless Floating Stealth HUD.

Features:
1. Frameless & Borderless (No OS borders, no address bar, no tabs).
2. Native Win32 Layered Transparency (WS_EX_LAYERED + LWA_ALPHA).
3. Zoom/Teams Screen-Share Invisibility (SetWindowDisplayAffinity + WDA_EXCLUDEFROMCAPTURE).
4. Always-on-top floating above Zoom, Google Meet, Teams, VS Code, and LeetCode.
5. Draggable anywhere on screen via .pywebview-drag-region.
"""

import ctypes
import os
import sys
import webview

user32 = ctypes.windll.user32
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
LWA_ALPHA = 0x00000002
WDA_EXCLUDEFROMCAPTURE = 0x00000011

target_window = None


dwmapi = getattr(ctypes.windll, "dwmapi", None)


class MARGINS(ctypes.Structure):
    _fields_ = [
        ("cxLeftWidth", ctypes.c_int),
        ("cxRightWidth", ctypes.c_int),
        ("cyTopHeight", ctypes.c_int),
        ("cyBottomHeight", ctypes.c_int),
    ]


def apply_stealth_attributes(percent: int = 85) -> bool:
    """Apply native Win32 layered transparency and screen-share exclusion."""
    global target_window
    if not target_window or not getattr(target_window, "native", None):
        return False
    try:
        handle_obj = target_window.native.Handle
        if hasattr(handle_obj, "ToInt64"):
            hwnd = int(handle_obj.ToInt64())
        elif hasattr(handle_obj, "ToInt32"):
            hwnd = int(handle_obj.ToInt32())
        else:
            hwnd = int(handle_obj)

        # 1. Extend DWM Glass Frame into entire client area
        if dwmapi:
            try:
                margins = MARGINS(-1, -1, -1, -1)
                dwmapi.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))
            except Exception:
                pass

        # 2. Apply OS Alpha Transparency
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED)
        alpha = int(255 * (max(20, min(100, percent)) / 100.0))
        user32.SetLayeredWindowAttributes(hwnd, 0, alpha, LWA_ALPHA)

        # 3. Apply Screen-Share Invisibility (Exclude from Zoom, Teams, Google Meet screen capture)
        affinity_res = user32.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE)

        # 4. Bring window directly to front
        try:
            user32.SetForegroundWindow(hwnd)
        except Exception:
            pass

        print(
            f"Stealth applied: {percent}% opacity, Screen-Share Exclude={affinity_res} (HWND: {hwnd})",
            flush=True,
        )
        return True
    except Exception as exc:
        print(f"Failed to apply stealth attributes: {exc}", flush=True)
        return False


class StealthApi:
    """Exposed to frontend JS via window.pywebview.api."""

    def set_opacity(self, percent: int) -> bool:
        return apply_stealth_attributes(percent)

    def minimize_window(self) -> None:
        if target_window:
            target_window.minimize()

    def close_window(self) -> None:
        if target_window:
            target_window.destroy()

    def drag_window(self) -> None:
        """Native Win32 butter-smooth window dragging."""
        global target_window
        if not target_window or not getattr(target_window, "native", None):
            return
        try:
            handle_obj = target_window.native.Handle
            hwnd = int(handle_obj.ToInt64() if hasattr(handle_obj, "ToInt64") else (handle_obj.ToInt32() if hasattr(handle_obj, "ToInt32") else handle_obj))
            user32.ReleaseCapture()
            user32.SendMessageW(hwnd, 0x00A1, 2, 0)
        except Exception as exc:
            print(f"Drag window error: {exc}", flush=True)


def main():
    global target_window
    import argparse
    import urllib.parse

    parser = argparse.ArgumentParser()
    parser.add_argument("--role", default="", help="Target job role")
    args, _ = parser.parse_known_args()

    base_url = "http://localhost:3000/?mode=hud"
    if args.role:
        target_url = f"{base_url}&role={urllib.parse.quote(args.role)}"
    else:
        target_url = base_url

    print("=" * 65, flush=True)
    print("  DIDI MADAT KARO MERI • PARAKEET-STYLE STEALTH HUD", flush=True)
    print("=" * 65, flush=True)
    print(f"Connecting to: {target_url}", flush=True)
    print("• Frameless HUD: Enabled (No OS borders, no tabs)", flush=True)
    print("• True Glass Transparency: Enabled (transparent=True)", flush=True)
    print("• Screen-Share Invisibility: Enabled (WDA_EXCLUDEFROMCAPTURE)", flush=True)
    print("• Always-on-top: Enabled", flush=True)
    print("=" * 65, flush=True)

    api = StealthApi()
    target_window = webview.create_window(
        title="DIDI MADAT KARO MERI • Stealth Cockpit",
        url=target_url,
        width=1150,
        height=720,
        frameless=True,
        on_top=True,
        resizable=True,
        transparent=True,
        easy_drag=False,
        js_api=api,
    )

    # When window appears on screen, apply glass transparency & screen-share exclusion
    target_window.events.shown += lambda: apply_stealth_attributes(85)

    webview.start(debug=False)


if __name__ == "__main__":
    main()
