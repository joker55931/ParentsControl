from __future__ import annotations

import ctypes
import platform
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class ActivitySnapshot:
    captured_at: datetime
    app_name: str
    window_title: str
    process_id: int | None = None
    url: str | None = None
    browser_title: str | None = None
    idle: bool = False

    @property
    def activity_key(self) -> tuple[str, str, str | None]:
        return (self.app_name, self.window_title, self.url)


class ActivityCollector:
    def capture(self) -> ActivitySnapshot:
        system = platform.system().lower()
        if system == "windows":
            return self._capture_windows()
        if system == "darwin":
            return self._capture_macos()
        return ActivitySnapshot(
            captured_at=datetime.now(),
            app_name="unsupported-platform",
            window_title=f"Activity capture is not implemented for {platform.system()}",
        )

    def _capture_windows(self) -> ActivitySnapshot:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()

        length = user32.GetWindowTextLengthW(hwnd)
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        title = buffer.value.strip()

        process_id = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process_id))
        pid = int(process_id.value)

        return ActivitySnapshot(
            captured_at=datetime.now(),
            app_name=_windows_process_name(pid),
            window_title=title or "(no title)",
            process_id=pid,
        )

    def _capture_macos(self) -> ActivitySnapshot:
        script = (
            'tell application "System Events" to get name of first application process '
            'whose frontmost is true'
        )
        app_name = _run_osascript(script) or "unknown"
        title_script = (
            'tell application "System Events"\n'
            'set frontApp to first application process whose frontmost is true\n'
            'try\n'
            'get name of first window of frontApp\n'
            'on error\n'
            'return ""\n'
            'end try\n'
            'end tell'
        )
        title = _run_osascript(title_script) or "(no title)"
        return ActivitySnapshot(datetime.now(), app_name=app_name, window_title=title)


def _windows_process_name(pid: int) -> str:
    kernel32 = ctypes.windll.kernel32
    psapi = ctypes.windll.psapi

    process_query_limited_information = 0x1000
    process_vm_read = 0x0010
    handle = kernel32.OpenProcess(
        process_query_limited_information | process_vm_read,
        False,
        pid,
    )
    if not handle:
        return f"pid:{pid}"

    try:
        buffer = ctypes.create_unicode_buffer(1024)
        if psapi.GetModuleFileNameExW(handle, None, buffer, 1024) == 0:
            return f"pid:{pid}"
        return Path(buffer.value).name or f"pid:{pid}"
    finally:
        kernel32.CloseHandle(handle)


def _run_osascript(script: str) -> str:
    try:
        result = subprocess.run(
            ["osascript", "-e", script],
            check=False,
            capture_output=True,
            text=True,
            timeout=2,
        )
    except Exception:
        return ""
    return result.stdout.strip()
