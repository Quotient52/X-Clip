"""Tests for Linux XDG autostart integration."""

from __future__ import annotations

from pathlib import Path

from xclip.config import autostart


def test_linux_autostart_writes_and_removes_desktop_entry(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(autostart.sys, "platform", "linux")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    assert autostart.set_autostart(True)
    desktop_file = tmp_path / "autostart" / "xclip.desktop"
    assert desktop_file.is_file()
    assert 'Exec="' in desktop_file.read_text(encoding="utf-8")
    assert autostart.is_autostart_enabled()

    assert autostart.set_autostart(False)
    assert not desktop_file.exists()
    assert not autostart.is_autostart_enabled()
