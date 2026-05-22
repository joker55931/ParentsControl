from __future__ import annotations

import ctypes
import platform
import subprocess


def show_notification(title: str, message: str) -> None:
    system = platform.system().lower()
    if system == "windows":
        _show_windows_message(title, message)
    elif system == "darwin":
        _show_macos_notification(title, message)
    else:
        print(f"{title}: {message}")


def _show_windows_message(title: str, message: str) -> None:
    try:
        from win10toast import ToastNotifier

        ToastNotifier().show_toast(title, message, duration=8, threaded=True)
        return
    except Exception:
        pass

    ctypes.windll.user32.MessageBoxW(0, message, title, 0x40)


def _show_macos_notification(title: str, message: str) -> None:
    script = f'display notification "{_escape(message)}" with title "{_escape(title)}"'
    subprocess.run(["osascript", "-e", script], check=False)


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')
