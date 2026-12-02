"""Instant zero-reencode clip extraction and thumbnail generation."""

from __future__ import annotations

import csv
import io
import logging
import math
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from xclip.capture.replay_buffer import SEGMENT_SECONDS, ReplayBuffer
from xclip.utils.paths import find_ffmpeg_executable

logger = logging.getLogger("xclip.saver")


def build_concat_file_content(segments: list[Path]) -> str:
    """Format an FFmpeg concat demuxer manifest with escaped POSIX paths."""
    lines: list[str] = []
    for seg in segments:
        escaped = seg.resolve().as_posix().replace("'", r"'\''")
        lines.append(f"file '{escaped}'")
    return "\n".join(lines) + "\n"


def get_thumbnail_path(clip_path: Path) -> Path:
    """Return the cached thumbnail path for a saved MP4 clip."""
    thumb_dir = clip_path.parent / ".thumbs"
    thumb_dir.mkdir(parents=True, exist_ok=True)
    return thumb_dir / f"{clip_path.stem}.jpg"


def generate_thumbnail(clip_path: Path, ffmpeg_bin: str | None = None) -> Path | None:
    """Extract a single preview frame quickly for the clips grid."""
    exe = ffmpeg_bin or find_ffmpeg_executable("ffmpeg")
    thumb_path = get_thumbnail_path(clip_path)
    creation_flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    cmd = [
        exe,
        "-hide_banner",
        "-loglevel", "error",
        "-y",
        "-ss", "0.5",
        "-i", str(clip_path),
        "-frames:v", "1",
        "-vf", "scale=480:-1",
        str(thumb_path),
    ]
    try:
        proc = subprocess.run(
            cmd, capture_output=True, timeout=8, creationflags=creation_flags, check=False
        )
        if proc.returncode == 0 and thumb_path.is_file():
            return thumb_path
    except (OSError, subprocess.SubprocessError) as exc:
        logger.debug("Thumbnail generation failed for %s: %s", clip_path, exc)
    return None


class ClipSaver:
    """Extracts the last N seconds from the rolling buffer without re-encoding."""

    def __init__(self, buffer: ReplayBuffer, output_dir: Path, duration_seconds: int) -> None:
        self._buffer = buffer
        self._output_dir = Path(output_dir)
        self._duration_seconds = duration_seconds
        self._ffmpeg = find_ffmpeg_executable("ffmpeg")
        self._ffprobe = find_ffmpeg_executable("ffprobe")

    def update_config(self, output_dir: Path, duration_seconds: int) -> None:
        self._output_dir = Path(output_dir)
        self._duration_seconds = duration_seconds

    def save_replay(self) -> Path:
        """Remux buffered segments into an MP4 file and return its path."""
        segments = self._buffer.snapshot_segments()
        if not segments:
            raise RuntimeError("No buffered video segments available yet.")

        self._output_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S-%f")
        output_path = self._output_dir / f"X-Clip_{timestamp}.mp4"

        manifest_content = build_concat_file_content(segments)
        creation_flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", encoding="utf-8", delete=False
        ) as manifest_file:
            manifest_file.write(manifest_content)
            manifest_path = Path(manifest_file.name)

        try:
            probe = subprocess.run(
                [
                    self._ffprobe,
                    "-v", "error",
                    "-i", str(segments[-1]),
                    "-show_packets",
                    "-show_entries", "packet=pts_time,duration_time",
                    "-of", "csv=p=0",
                ],
                capture_output=True,
                text=True,
                timeout=10,
                creationflags=creation_flags,
                check=False,
            )
            if probe.returncode != 0:
                raise RuntimeError(probe.stderr.strip() or "FFprobe could not inspect the buffer.")
            first_packet_time: float | None = None
            last_packet_end = 0.0
            for row in csv.reader(io.StringIO(probe.stdout)):
                if len(row) < 2:
                    continue
                try:
                    packet_time = float(row[0])
                    packet_duration = float(row[1])
                except ValueError:
                    continue
                if not math.isfinite(packet_time) or not math.isfinite(packet_duration):
                    continue
                first_packet_time = (
                    packet_time
                    if first_packet_time is None
                    else min(first_packet_time, packet_time)
                )
                last_packet_end = max(last_packet_end, packet_time + packet_duration)
            if first_packet_time is None or last_packet_end <= first_packet_time:
                raise RuntimeError("FFprobe returned an invalid buffer duration.")

            buffered_seconds = (
                (len(segments) - 1) * SEGMENT_SECONDS
                + last_packet_end
                - first_packet_time
            )
            seek_seconds = max(0.0, buffered_seconds - self._duration_seconds)
            cmd = [
                self._ffmpeg,
                "-hide_banner",
                "-loglevel", "error",
                "-y",
                "-f", "concat",
                "-safe", "0",
                "-ss", f"{seek_seconds:.6f}",
                "-i", str(manifest_path),
                "-c", "copy",
                "-movflags", "+faststart",
                str(output_path),
            ]
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=20,
                creationflags=creation_flags,
                check=False,
            )
            if proc.returncode != 0 or not output_path.is_file():
                output_path.unlink(missing_ok=True)
                raise RuntimeError(proc.stderr.strip() or "FFmpeg clip mux failed.")
        finally:
            manifest_path.unlink(missing_ok=True)

        generate_thumbnail(output_path, self._ffmpeg)
        logger.info("Saved replay clip: %s", output_path)
        return output_path
