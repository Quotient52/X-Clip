"""Tests for rolling buffer segment pruning, command building, and concat manifest."""

from __future__ import annotations

from pathlib import Path

from xclip.capture.clip_saver import build_concat_file_content
from xclip.capture.replay_buffer import ReplayBuffer, parse_resolution, prune_old_segments
from xclip.config.settings import AppSettings


def test_prune_old_segments_keeps_latest(tmp_path: Path) -> None:
    for idx in range(8):
        (tmp_path / f"seg_{idx:06d}.ts").write_bytes(b"data")

    remaining = prune_old_segments(tmp_path, keep_count=4)
    assert [p.name for p in remaining] == [
        "seg_000004.ts",
        "seg_000005.ts",
        "seg_000006.ts",
        "seg_000007.ts",
    ]
    assert len(list(tmp_path.glob("seg_*.ts"))) == 4


def test_parse_resolution() -> None:
    assert parse_resolution("native") is None
    assert parse_resolution("1920x1080") == (1920, 1080)
    assert parse_resolution("bad") is None


def test_replay_buffer_snapshot_and_command(tmp_path: Path) -> None:
    settings = AppSettings(duration_seconds=10, fps=60, resolution="1280x720", quality="medium")
    buf = ReplayBuffer(settings, buffer_dir=tmp_path)

    for idx in range(10):
        (tmp_path / f"seg_{idx:06d}.ts").write_bytes(b"ts")
    (tmp_path / "seg_000010.ts").write_bytes(b"")  # empty active segment excluded

    snap = buf.snapshot_segments()
    assert len(snap) == 6
    assert snap[-1].name == "seg_000009.ts"

    cmd = buf.build_ffmpeg_command()
    assert "scale=1280:720" in " ".join(cmd)
    assert "-segment_time" in cmd


def test_snapshot_skips_segment_pruned_during_scan(
    tmp_path: Path, monkeypatch
) -> None:
    disappearing = tmp_path / "seg_000001.ts"
    available = tmp_path / "seg_000002.ts"
    disappearing.write_bytes(b"old")
    available.write_bytes(b"new")
    buf = ReplayBuffer(AppSettings(), buffer_dir=tmp_path)
    original_stat = Path.stat

    def stat_with_pruned_segment(path: Path, *args, **kwargs):
        if path == disappearing:
            raise FileNotFoundError(path)
        return original_stat(path, *args, **kwargs)

    monkeypatch.setattr(Path, "stat", stat_with_pruned_segment)

    assert buf.snapshot_segments() == [available]


def test_build_concat_file_content(tmp_path: Path) -> None:
    seg = tmp_path / "seg_000001.ts"
    seg.write_bytes(b"x")
    manifest = build_concat_file_content([seg])
    assert manifest.startswith("file '")
    assert "seg_000001.ts'" in manifest
