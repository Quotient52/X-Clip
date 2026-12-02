"""Hardware video encoder detection and FFmpeg encoding argument builder."""

from __future__ import annotations

import logging
import subprocess
import sys
from functools import lru_cache

from xclip.utils.paths import find_ffmpeg_executable

logger = logging.getLogger("xclip.encoder")

# Quality presets mapped to target bitrate (hardware) and CRF (software).
QUALITY_PRESETS: dict[str, tuple[str, int]] = {
    "low": ("4M", 28),
    "medium": ("8M", 23),
    "high": ("16M", 19),
    "ultra": ("30M", 15),
}


@lru_cache(maxsize=1)
def get_available_encoders(ffmpeg_bin: str | None = None) -> set[str]:
    """Query FFmpeg once for supported H.264 encoders."""
    exe = ffmpeg_bin or find_ffmpeg_executable("ffmpeg")
    try:
        proc = subprocess.run(
            [exe, "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        encoders: set[str] = set()
        for line in proc.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0].startswith("V"):
                encoders.add(parts[1])
        return encoders
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("Could not probe FFmpeg encoders: %s", exc)
        return set()


@lru_cache(maxsize=1)
def has_ddagrab_filter(ffmpeg_bin: str | None = None) -> bool:
    """Return True if FFmpeg supports DXGI Desktop Duplication (ddagrab)."""
    if sys.platform != "win32":
        return False
    exe = ffmpeg_bin or find_ffmpeg_executable("ffmpeg")
    try:
        proc = subprocess.run(
            [exe, "-hide_banner", "-filters"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return "ddagrab" in proc.stdout
    except (OSError, subprocess.SubprocessError):
        return False


def select_video_encoder(ffmpeg_bin: str | None = None) -> str:
    """Pick the fastest available H.264 encoder for the current platform."""
    available = get_available_encoders(ffmpeg_bin)
    candidates = (
        ["h264_videotoolbox", "libx264"]
        if sys.platform == "darwin"
        else ["h264_nvenc", "h264_amf", "h264_qsv", "libx264"]
    )
    for codec in candidates:
        if codec in available:
            return codec
    return "libx264"


def build_encoder_args(encoder: str, quality: str, fps: int) -> list[str]:
    """Build low-latency FFmpeg video encoding arguments."""
    bitrate, crf = QUALITY_PRESETS.get(quality, QUALITY_PRESETS["high"])
    gop = str(max(fps, fps * 2))

    if encoder == "h264_nvenc":
        return [
            "-c:v", "h264_nvenc",
            "-preset", "p4",
            "-tune", "ll",
            "-rc", "vbr",
            "-b:v", bitrate,
            "-maxrate", bitrate,
            "-bufsize", bitrate,
            "-pix_fmt", "yuv420p",
            "-g", gop,
        ]
    if encoder == "h264_amf":
        return [
            "-c:v", "h264_amf",
            "-usage", "lowlatency",
            "-b:v", bitrate,
            "-pix_fmt", "yuv420p",
            "-g", gop,
        ]
    if encoder == "h264_qsv":
        return [
            "-c:v", "h264_qsv",
            "-preset", "veryfast",
            "-b:v", bitrate,
            "-pix_fmt", "nv12",
            "-g", gop,
        ]
    if encoder == "h264_videotoolbox":
        return [
            "-c:v", "h264_videotoolbox",
            "-realtime", "1",
            "-b:v", bitrate,
            "-pix_fmt", "yuv420p",
            "-g", gop,
        ]

    # Software fallback tuned for minimal CPU usage during live gaming.
    return [
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-tune", "zerolatency",
        "-crf", str(crf),
        "-pix_fmt", "yuv420p",
        "-g", gop,
    ]
