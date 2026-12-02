"""Tests for safe desktop-audio device discovery."""

from __future__ import annotations

from subprocess import CompletedProcess

from xclip.capture.audio import _discover_windows_dshow_audio


def test_windows_audio_uses_loopback_device_not_microphone(monkeypatch) -> None:
    monkeypatch.setattr(
        "xclip.capture.audio.subprocess.run",
        lambda *args, **kwargs: CompletedProcess(
            args[0],
            0,
            stderr='"Microphone (USB)" (audio)\n"Stereo Mix (Realtek)" (audio)\n',
            stdout="",
        ),
    )

    assert _discover_windows_dshow_audio("ffmpeg") == [
        "-f",
        "dshow",
        "-i",
        "audio=Stereo Mix (Realtek)",
    ]


def test_windows_audio_does_not_fall_back_to_microphone(monkeypatch) -> None:
    monkeypatch.setattr(
        "xclip.capture.audio.subprocess.run",
        lambda *args, **kwargs: CompletedProcess(
            args[0], 0, stderr='"Microphone (USB)" (audio)\n', stdout=""
        ),
    )

    assert _discover_windows_dshow_audio("ffmpeg") == []
