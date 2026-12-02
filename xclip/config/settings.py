"""Persistent application settings for X-Clip."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from xclip.utils.paths import get_default_clips_dir, get_settings_path

VALID_QUALITIES = {"low", "medium", "high", "ultra"}
VALID_FPS = {30, 60, 120}
VALID_RESOLUTIONS = {"native", "2560x1440", "1920x1080", "1280x720"}


@dataclass
class AppSettings:
    """User-configurable settings with safe defaults."""

    hotkey: str = "alt+f10"
    duration_seconds: int = 30
    fps: int = 60
    resolution: str = "native"
    quality: str = "high"
    output_dir: Path = field(default_factory=get_default_clips_dir)
    show_osd: bool = True
    capture_audio: bool = False
    autostart: bool = False
    start_minimized: bool = False
    setup_completed: bool = False

    def __post_init__(self) -> None:
        self.output_dir = Path(self.output_dir)
        self.hotkey = (self.hotkey or "alt+f10").strip().lower()
        self.duration_seconds = max(5, min(300, int(self.duration_seconds)))
        if int(self.fps) not in VALID_FPS:
            self.fps = 60
        else:
            self.fps = int(self.fps)
        if self.resolution not in VALID_RESOLUTIONS:
            self.resolution = "native"
        if self.quality not in VALID_QUALITIES:
            self.quality = "high"

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["output_dir"] = str(self.output_dir)
        return data

    @classmethod
    def from_dict(cls, raw: dict[str, object]) -> AppSettings:
        defaults = cls()
        return cls(
            hotkey=str(raw.get("hotkey", defaults.hotkey)),
            duration_seconds=int(raw.get("duration_seconds", defaults.duration_seconds)),
            fps=int(raw.get("fps", defaults.fps)),
            resolution=str(raw.get("resolution", defaults.resolution)),
            quality=str(raw.get("quality", defaults.quality)),
            output_dir=Path(str(raw.get("output_dir", defaults.output_dir))),
            show_osd=bool(raw.get("show_osd", defaults.show_osd)),
            capture_audio=bool(raw.get("capture_audio", defaults.capture_audio)),
            autostart=bool(raw.get("autostart", defaults.autostart)),
            start_minimized=bool(raw.get("start_minimized", defaults.start_minimized)),
            setup_completed=bool(raw.get("setup_completed", False)),
        )


def load_settings(path: Path | None = None) -> AppSettings:
    """Load settings from JSON, falling back to defaults if missing or corrupt."""
    target = path or get_settings_path()
    if not target.is_file():
        settings = AppSettings()
        save_settings(settings, target)
        return settings

    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return AppSettings()
        return AppSettings.from_dict(raw)
    except (OSError, ValueError, TypeError):
        return AppSettings()


def save_settings(settings: AppSettings, path: Path | None = None) -> Path:
    """Atomically write settings to disk to avoid partial JSON writes."""
    target = path or get_settings_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(settings.to_dict(), indent=2)

    fd, tmp_name = tempfile.mkstemp(
        prefix=".settings_", suffix=".tmp", dir=str(target.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(tmp_name, target)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise
    return target
