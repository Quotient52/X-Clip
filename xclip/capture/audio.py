"""Cross-platform audio input discovery for desktop/loopback capture."""

from __future__ import annotations

import logging
import re
import subprocess
import sys

from xclip.utils.paths import find_ffmpeg_executable

logger = logging.getLogger("xclip.audio")


def discover_default_audio_args(ffmpeg_bin: str | None = None) -> list[str]:
    """Return FFmpeg audio input flags if a capture device is available."""
    exe = ffmpeg_bin or find_ffmpeg_executable("ffmpeg")
    if sys.platform == "win32":
        return _discover_windows_dshow_audio(exe)
    if sys.platform == "darwin":
        return _discover_macos_audio(exe)
    return []


def _discover_windows_dshow_audio(ffmpeg_bin: str) -> list[str]:
    try:
        proc = subprocess.run(
            [ffmpeg_bin, "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        matches = re.findall(r'"([^"]+)"\s*\(audio\)', proc.stderr)
        # Do not silently capture a microphone when desktop loopback is unavailable.
        loopback_devices = [
            name
            for name in matches
            if any(k in name.lower() for k in ("stereo mix", "virtual", "loopback", "cable"))
        ]
        chosen = loopback_devices[0] if loopback_devices else None
        if chosen:
            return ["-f", "dshow", "-i", f"audio={chosen}"]
    except (OSError, subprocess.SubprocessError) as exc:
        logger.debug("Windows audio probe skipped: %s", exc)
    return []


def _discover_macos_audio(ffmpeg_bin: str) -> list[str]:
    try:
        proc = subprocess.run(
            [ffmpeg_bin, "-hide_banner", "-list_devices", "true", "-f", "avfoundation", "-i", ""],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        in_audio = False
        for line in proc.stderr.splitlines():
            if "AVFoundation audio devices:" in line:
                in_audio = True
                continue
            if in_audio:
                match = re.search(r"\[(\d+)\]\s+(.+)$", line)
                if match and any(
                    k in match.group(2).lower()
                    for k in ("blackhole", "loopback", "soundflower")
                ):
                    return ["-f", "avfoundation", "-i", f":{match.group(1)}"]
    except (OSError, subprocess.SubprocessError) as exc:
        logger.debug("macOS audio probe skipped: %s", exc)
    return []
