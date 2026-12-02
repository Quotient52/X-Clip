"""Runtime dependency checks used by first-run setup."""

from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from xclip.utils.paths import find_ffmpeg_executable


@dataclass(frozen=True)
class ToolStatus:
    name: str
    path: str | None
    version: str | None
    error: str | None = None

    @property
    def available(self) -> bool:
        return self.path is not None and self.version is not None


def check_media_tool(name: str) -> ToolStatus:
    """Locate a media tool and verify that it can execute."""
    executable = find_ffmpeg_executable(name)
    if not Path(executable).is_file():
        return ToolStatus(name, None, None, "Not found on PATH")

    creation_flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    try:
        result = subprocess.run(
            [executable, "-version"],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=creation_flags,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return ToolStatus(name, executable, None, str(exc))

    if result.returncode != 0:
        return ToolStatus(name, executable, None, result.stderr.strip() or "Version check failed")

    first_line = result.stdout.splitlines()[0] if result.stdout.splitlines() else ""
    if not first_line:
        return ToolStatus(name, executable, None, "Version output was empty")
    return ToolStatus(name, executable, first_line)


def check_media_tools() -> tuple[ToolStatus, ToolStatus]:
    return check_media_tool("ffmpeg"), check_media_tool("ffprobe")
