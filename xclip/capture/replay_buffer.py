"""Low-overhead rolling FFmpeg segment buffer for instant replay."""

from __future__ import annotations

import logging
import math
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path
from typing import Callable

from xclip.capture.audio import discover_default_audio_args
from xclip.capture.encoder import (
    build_encoder_args,
    has_ddagrab_filter,
    select_video_encoder,
)
from xclip.config.settings import AppSettings
from xclip.utils.paths import find_ffmpeg_executable, get_buffer_dir

logger = logging.getLogger("xclip.buffer")

SEGMENT_SECONDS = 2


def parse_resolution(resolution: str) -> tuple[int, int] | None:
    """Parse 'WIDTHxHEIGHT' strings; return None for native resolution."""
    if not resolution or resolution.lower() == "native":
        return None
    parts = resolution.lower().split("x")
    if len(parts) != 2:
        return None
    try:
        return int(parts[0]), int(parts[1])
    except ValueError:
        return None


def prune_old_segments(buffer_dir: Path, keep_count: int) -> list[Path]:
    """Delete oldest MPEG-TS segments beyond keep_count; return remaining ordered."""
    segments = sorted(buffer_dir.glob("seg_*.ts"))
    if len(segments) <= keep_count:
        return segments

    to_delete = segments[: len(segments) - keep_count]
    for old_seg in to_delete:
        try:
            old_seg.unlink(missing_ok=True)
        except OSError:
            pass
    return segments[len(segments) - keep_count :]


class ReplayBuffer:
    """Continuously records short segments into a bounded rolling ring."""

    def __init__(
        self,
        settings: AppSettings,
        buffer_dir: Path | None = None,
        on_state_changed: Callable[[bool, str], None] | None = None,
    ) -> None:
        self._settings = settings
        self._buffer_dir = buffer_dir or get_buffer_dir()
        self._on_state_changed = on_state_changed
        self._ffmpeg = find_ffmpeg_executable("ffmpeg")

        self._lock = threading.Lock()
        self._process: subprocess.Popen[bytes] | None = None
        self._stop_event = threading.Event()
        self._monitor_thread: threading.Thread | None = None
        self._stderr_thread: threading.Thread | None = None
        self._stderr_tail: deque[str] = deque(maxlen=30)
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def buffer_dir(self) -> Path:
        return self._buffer_dir

    def max_segments(self) -> int:
        """Keep enough segments to cover duration plus a 2-segment safety margin."""
        return max(3, math.ceil(self._settings.duration_seconds / SEGMENT_SECONDS) + 2)

    def start(self) -> None:
        """Start the background capture process and segment pruner."""
        with self._lock:
            if self._running:
                return
            self._clear_buffer_dir()
            self._stop_event.clear()
            self._stderr_tail.clear()
            cmd = self.build_ffmpeg_command()
            logger.info("Starting replay buffer: %s", " ".join(cmd))

            creation_flags = (
                subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )
            try:
                self._process = subprocess.Popen(
                    cmd,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    creationflags=creation_flags,
                )
            except OSError as exc:
                logger.error("Failed to launch FFmpeg: %s", exc)
                self._notify(False, "FFmpeg missing")
                return

            self._running = True
            self._stderr_thread = threading.Thread(
                target=self._drain_stderr,
                args=(self._process,),
                name="xclip-ffmpeg-stderr",
                daemon=True,
            )
            self._stderr_thread.start()
            self._monitor_thread = threading.Thread(
                target=self._monitor_loop, name="xclip-buffer-monitor", daemon=True
            )
            self._monitor_thread.start()
            self._notify(True, "Buffer Active")

    def stop(self) -> None:
        """Gracefully terminate the background capture process."""
        with self._lock:
            self._stop_event.set()
            proc = self._process
            self._process = None
            self._running = False

        if proc is not None and proc.poll() is None:
            try:
                if proc.stdin:
                    proc.stdin.write(b"q\n")
                    proc.stdin.flush()
                proc.wait(timeout=3)
            except (OSError, subprocess.SubprocessError):
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.SubprocessError:
                    proc.kill()

        if self._monitor_thread and self._monitor_thread.is_alive():
            self._monitor_thread.join(timeout=2)
        self._notify(False, "Buffer Paused")

    def reconfigure(self, settings: AppSettings) -> None:
        """Restart the buffer cleanly with updated capture settings."""
        was_running = self._running
        if was_running:
            self.stop()
        self._settings = settings
        if was_running:
            self.start()

    def snapshot_segments(self) -> list[Path]:
        """Return ordered non-empty segments currently ready for clipping."""
        with self._lock:
            segments = sorted(self._buffer_dir.glob("seg_*.ts"))
        ready: list[Path] = []
        for segment in segments:
            try:
                if segment.stat().st_size > 0:
                    ready.append(segment)
            except FileNotFoundError:
                # The monitor may prune an old segment during this snapshot.
                continue
        needed = max(1, math.ceil(self._settings.duration_seconds / SEGMENT_SECONDS) + 1)
        return ready[-needed:]

    def build_ffmpeg_command(self) -> list[str]:
        """Construct the platform-optimal FFmpeg capture and segment command."""
        fps = self._settings.fps
        encoder = select_video_encoder(self._ffmpeg)
        target_res = parse_resolution(self._settings.resolution)
        audio_args = (
            discover_default_audio_args(self._ffmpeg)
            if self._settings.capture_audio
            else []
        )

        cmd: list[str] = [self._ffmpeg, "-hide_banner", "-loglevel", "warning", "-y"]
        vf_filters: list[str] = []

        if sys.platform == "win32":
            if has_ddagrab_filter(self._ffmpeg):
                # DXGI Desktop Duplication captures fullscreen DirectX/Vulkan/OpenGL games.
                cmd.extend([
                    "-f", "lavfi",
                    "-i", f"ddagrab=framerate={fps}:draw_mouse=1",
                ])
                vf_filters.append("hwdownload,format=bgra")
            else:
                cmd.extend([
                    "-f", "gdigrab",
                    "-framerate", str(fps),
                    "-draw_mouse", "1",
                    "-i", "desktop",
                ])
        elif sys.platform == "darwin":
            cmd.extend([
                "-f", "avfoundation",
                "-framerate", str(fps),
                "-capture_cursor", "1",
                "-i", "1:none",
            ])
        else:
            cmd.extend([
                "-f", "x11grab",
                "-framerate", str(fps),
                "-i", ":0.0",
            ])

        if audio_args:
            cmd.extend(audio_args)

        if target_res:
            w, h = target_res
            vf_filters.append(f"scale={w}:{h}")

        if vf_filters:
            cmd.extend(["-vf", ",".join(vf_filters)])

        cmd.extend(build_encoder_args(encoder, self._settings.quality, fps))

        if audio_args:
            cmd.extend(["-c:a", "aac", "-b:a", "160k"])
        else:
            cmd.append("-an")

        pattern = str(self._buffer_dir / "seg_%06d.ts")
        cmd.extend([
            "-f", "segment",
            "-segment_time", str(SEGMENT_SECONDS),
            "-reset_timestamps", "1",
            pattern,
        ])
        return cmd

    def _monitor_loop(self) -> None:
        while not self._stop_event.wait(timeout=1.0):
            prune_old_segments(self._buffer_dir, self.max_segments())
            proc = self._process
            if proc is not None and proc.poll() is not None:
                if self._stderr_thread and self._stderr_thread.is_alive():
                    self._stderr_thread.join(timeout=1)
                stderr_tail = "\n".join(self._stderr_tail)
                logger.error("Replay buffer exited unexpectedly (%s): %s", proc.returncode, stderr_tail)
                self._running = False
                self._notify(False, "Capture Error")
                return

    def _drain_stderr(self, proc: subprocess.Popen[bytes]) -> None:
        if proc.stderr is None:
            return
        for line in iter(proc.stderr.readline, b""):
            message = line.decode("utf-8", errors="replace").strip()
            if message:
                self._stderr_tail.append(message)

    def _clear_buffer_dir(self) -> None:
        self._buffer_dir.mkdir(parents=True, exist_ok=True)
        for item in self._buffer_dir.glob("seg_*.ts"):
            try:
                item.unlink(missing_ok=True)
            except OSError:
                pass

    def _notify(self, active: bool, detail: str) -> None:
        if self._on_state_changed:
            self._on_state_changed(active, detail)
