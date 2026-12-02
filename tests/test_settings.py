"""Tests for persistent settings serialization and validation."""

from __future__ import annotations

from pathlib import Path

from xclip.config.settings import AppSettings, load_settings, save_settings


def test_settings_roundtrip_and_clamping(tmp_path: Path) -> None:
    cfg_path = tmp_path / "settings.json"
    original = AppSettings(
        hotkey="  Ctrl+Shift+F9 ",
        duration_seconds=999,
        fps=75,  # invalid -> falls back to 60
        resolution="1920x1080",
        quality="invalid-tier",  # invalid -> falls back to high
        output_dir=tmp_path / "clips",
        show_osd=False,
        capture_audio=True,
        autostart=True,
        start_minimized=True,
    )
    save_settings(original, cfg_path)
    loaded = load_settings(cfg_path)

    assert loaded.hotkey == "ctrl+shift+f9"
    assert loaded.duration_seconds == 300
    assert loaded.fps == 60
    assert loaded.resolution == "1920x1080"
    assert loaded.quality == "high"
    assert loaded.output_dir == tmp_path / "clips"
    assert loaded.show_osd is False
    assert loaded.capture_audio is True
    assert loaded.autostart is True
    assert loaded.start_minimized is True
    assert loaded.setup_completed is False


def test_load_settings_recovers_from_corrupt_json(tmp_path: Path) -> None:
    cfg_path = tmp_path / "settings.json"
    cfg_path.write_text("{not valid json", encoding="utf-8")

    loaded = load_settings(cfg_path)
    assert loaded.hotkey == "alt+f10"
    assert loaded.duration_seconds == 30


def test_legacy_settings_require_first_run_setup() -> None:
    loaded = AppSettings.from_dict({"hotkey": "ctrl+f9"})
    assert loaded.setup_completed is False


def test_invalid_resolution_falls_back_to_native() -> None:
    assert AppSettings(resolution="invalid").resolution == "native"
