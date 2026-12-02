"""Cross-platform launch-on-boot integration."""

from __future__ import annotations

import logging
import os
import plistlib
import shlex
import sys
from pathlib import Path

logger = logging.getLogger("xclip.autostart")

_WIN_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_APP_REG_NAME = "X-Clip"
_MAC_LABEL = "com.xclip.app"


def _launch_command_parts() -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, "--minimized"]
    return [sys.executable, "-m", "xclip", "--minimized"]


def _mac_plist_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{_MAC_LABEL}.plist"


def _linux_desktop_path() -> Path:
    config_home = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return config_home / "autostart" / "xclip.desktop"


def set_autostart(enabled: bool) -> bool:
    """Enable or disable launching X-Clip on user login."""
    try:
        if sys.platform == "win32":
            return _set_windows_autostart(enabled)
        if sys.platform == "darwin":
            return _set_macos_autostart(enabled)
        if sys.platform.startswith("linux"):
            return _set_linux_autostart(enabled)
        logger.info("Autostart is not supported on this platform.")
        return False
    except Exception as exc:
        logger.warning("Failed to update autostart (%s): %s", enabled, exc)
        return False


def is_autostart_enabled() -> bool:
    """Check whether X-Clip is currently configured to launch at login."""
    try:
        if sys.platform == "win32":
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _WIN_RUN_KEY, 0, winreg.KEY_READ) as key:
                winreg.QueryValueEx(key, _APP_REG_NAME)
                return True
        if sys.platform == "darwin":
            return _mac_plist_path().is_file()
        if sys.platform.startswith("linux"):
            return _linux_desktop_path().is_file()
    except OSError:
        return False
    return False


def _set_windows_autostart(enabled: bool) -> bool:
    import winreg

    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER, _WIN_RUN_KEY, 0, winreg.KEY_SET_VALUE
    ) as key:
        if enabled:
            cmd = " ".join(f'"{part}"' if " " in part else part for part in _launch_command_parts())
            winreg.SetValueEx(key, _APP_REG_NAME, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(key, _APP_REG_NAME)
            except FileNotFoundError:
                pass
    return True


def _set_macos_autostart(enabled: bool) -> bool:
    plist_file = _mac_plist_path()
    if not enabled:
        if plist_file.exists():
            plist_file.unlink()
        return True

    plist_file.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "Label": _MAC_LABEL,
        "ProgramArguments": _launch_command_parts(),
        "RunAtLoad": True,
        "KeepAlive": False,
        "StandardOutPath": str(Path.home() / "Library" / "Logs" / "xclip.out.log"),
        "StandardErrorPath": str(Path.home() / "Library" / "Logs" / "xclip.err.log"),
    }
    with plist_file.open("wb") as handle:
        plistlib.dump(data, handle)
    logger.debug("Wrote LaunchAgent plist: %s (%s)", plist_file, shlex.join(_launch_command_parts()))
    return True


def _set_linux_autostart(enabled: bool) -> bool:
    desktop_file = _linux_desktop_path()
    if not enabled:
        if desktop_file.exists():
            desktop_file.unlink()
        return True

    desktop_file.parent.mkdir(parents=True, exist_ok=True)
    escaped_parts = []
    for part in _launch_command_parts():
        escaped = part.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%")
        escaped_parts.append(f'"{escaped}"')
    contents = "\n".join(
        (
            "[Desktop Entry]",
            "Type=Application",
            "Name=X-Clip",
            f"Exec={' '.join(escaped_parts)}",
            "Terminal=false",
            "X-GNOME-Autostart-enabled=true",
            "",
        )
    )
    desktop_file.write_text(contents, encoding="utf-8")
    return True
