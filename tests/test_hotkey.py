"""Tests for global hotkey parsing and pynput translation."""

from __future__ import annotations

import pytest

from xclip.input.hotkey import to_pynput_hotkey


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("alt+f10", "<alt>+<f10>"),
        ("Ctrl+Shift+R", "<ctrl>+<shift>+r"),
        ("cmd+space", "<cmd>+<space>"),
        ("win+f12", "<cmd>+<f12>"),
    ],
)
def test_to_pynput_hotkey(raw: str, expected: str) -> None:
    assert to_pynput_hotkey(raw) == expected


def test_to_pynput_hotkey_rejects_empty() -> None:
    with pytest.raises(ValueError):
        to_pynput_hotkey("   ")
