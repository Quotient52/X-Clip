"""Tests for failed FFmpeg remux handling."""

from __future__ import annotations

from pathlib import Path
from subprocess import CompletedProcess

import pytest

from xclip.capture.clip_saver import ClipSaver


class _Buffer:
    def __init__(self, segments: list[Path]) -> None:
        self._segments = segments

    def snapshot_segments(self) -> list[Path]:
        return self._segments


def test_failed_remux_is_reported_without_saving_full_buffer(
    tmp_path: Path, monkeypatch
) -> None:
    segment = tmp_path / "seg_000001.ts"
    segment.write_bytes(b"segment")
    commands = []

    def fail_remux(command, *args, **kwargs):
        commands.append(command)
        if command[0] == "ffprobe":
            return CompletedProcess(
                command,
                0,
                stdout="0.000000,0.100000\n6.000000,0.100000\n",
                stderr="",
            )
        return CompletedProcess(command, 1, stderr="remux failed", stdout="")

    monkeypatch.setattr(
        "xclip.capture.clip_saver.find_ffmpeg_executable",
        lambda name: name,
    )
    monkeypatch.setattr("xclip.capture.clip_saver.subprocess.run", fail_remux)
    saver = ClipSaver(_Buffer([segment]), tmp_path / "clips", 2)

    with pytest.raises(RuntimeError, match="remux failed"):
        saver.save_replay()

    assert [command[0] for command in commands] == ["ffprobe", "ffmpeg"]
    seek_index = commands[1].index("-ss")
    assert seek_index < commands[1].index("-i")
    assert float(commands[1][seek_index + 1]) == pytest.approx(4.1)
    assert list((tmp_path / "clips").glob("*.mp4")) == []
