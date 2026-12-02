"""Cross-platform filesystem path helpers for X-Clip."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from platformdirs import user_cache_dir, user_config_dir, user_data_dir, user_videos_dir

APP_NAME = "X-Clip"
APP_AUTHOR = "X-Clip"


def get_config_dir() -> Path:
    """Return and ensure the user configuration directory."""
    path = Path(user_config_dir(APP_NAME, APP_AUTHOR))
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_settings_path() -> Path:
    """Return the path to the persistent JSON settings file."""
    return get_config_dir() / "settings.json"


def get_buffer_dir() -> Path:
    """Return and ensure the rolling segment buffer directory."""
    # Prefer /dev/shm on Unix when available to keep ring segments in RAM.
    if sys.platform != "win32" and Path("/dev/shm").is_dir():
        path = Path("/dev/shm") / "xclip_buffer"
    else:
        path = Path(user_cache_dir(APP_NAME, APP_AUTHOR)) / "buffer"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_default_clips_dir() -> Path:
    """Return the default directory for saved replay clips without side effects."""
    videos_root = Path(user_videos_dir())
    if videos_root.exists():
        return videos_root / APP_NAME
    return Path(user_data_dir(APP_NAME, APP_AUTHOR)) / "Clips"


def get_log_dir() -> Path:
    """Return and ensure the application log directory."""
    path = Path(user_cache_dir(APP_NAME, APP_AUTHOR)) / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_logo_path() -> Path:
    """Return the bundled logo path, or the repository-root logo in development."""
    bundle_dir = getattr(sys, "_MEIPASS", None)
    root = Path(bundle_dir) if bundle_dir else Path(__file__).resolve().parents[2]
    return root / "X-Clip.ico"


def find_ffmpeg_executable(name: str = "ffmpeg") -> str:
    """Locate ffmpeg or ffprobe on PATH or next to a frozen executable."""
    exe_name = f"{name}.exe" if os.name == "nt" else name
    if getattr(sys, "frozen", False):
        bundled = Path(sys.executable).resolve().parent / exe_name
        if bundled.is_file():
            return str(bundled)

    found = shutil.which(name) or shutil.which(exe_name)
    if found:
        return found

    if sys.platform == "darwin" and name in {"ffmpeg", "ffprobe"}:
        for candidate in (
            Path("/opt/homebrew/bin") / name,
            Path("/usr/local/bin") / name,
        ):
            if candidate.is_file():
                return str(candidate)
    return exe_name
