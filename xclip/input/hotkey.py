"""Global non-blocking hotkey listener powered by pynput."""

from __future__ import annotations

import logging
import time
from typing import Any

from PySide6.QtCore import QObject, Signal

logger = logging.getLogger("xclip.hotkey")

_SPECIAL_TOKENS: dict[str, str] = {
    "ctrl": "<ctrl>",
    "control": "<ctrl>",
    "alt": "<alt>",
    "shift": "<shift>",
    "cmd": "<cmd>",
    "win": "<cmd>",
    "super": "<cmd>",
    "meta": "<cmd>",
    "space": "<space>",
    "enter": "<enter>",
    "return": "<enter>",
    "tab": "<tab>",
    "esc": "<esc>",
    "escape": "<esc>",
    "insert": "<insert>",
    "delete": "<delete>",
    "home": "<home>",
    "end": "<end>",
}


def to_pynput_hotkey(combo: str) -> str:
    """Convert 'ctrl+shift+f10' into pynput syntax '<ctrl>+<shift>+<f10>'."""
    tokens = [part.strip().lower() for part in combo.split("+") if part.strip()]
    if not tokens:
        raise ValueError("Hotkey cannot be empty.")

    converted: list[str] = []
    for token in tokens:
        if token in _SPECIAL_TOKENS:
            converted.append(_SPECIAL_TOKENS[token])
        elif token.startswith("f") and token[1:].isdigit() and 1 <= int(token[1:]) <= 24:
            converted.append(f"<{token}>")
        elif len(token) == 1:
            converted.append(token)
        else:
            converted.append(f"<{token}>")
    return "+".join(converted)


class HotkeyManager(QObject):
    """Registers a global hotkey and emits a Qt signal on press."""

    triggered = Signal()

    def __init__(self, hotkey: str, cooldown_seconds: float = 1.0, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._hotkey = hotkey
        self._cooldown_seconds = cooldown_seconds
        self._last_trigger = 0.0
        self._listener: Any = None

    def start(self) -> bool:
        """Start listening globally for the configured hotkey."""
        self.stop()
        try:
            from pynput import keyboard

            binding = to_pynput_hotkey(self._hotkey)
            self._listener = keyboard.GlobalHotKeys({binding: self._on_activated})
            self._listener.daemon = True
            self._listener.start()
            logger.info("Registered global hotkey: %s (%s)", self._hotkey, binding)
            return True
        except Exception as exc:
            logger.warning("Failed to register hotkey '%s': %s", self._hotkey, exc)
            self._listener = None
            return False

    def stop(self) -> None:
        """Stop the active global hotkey listener."""
        if self._listener is not None:
            try:
                self._listener.stop()
            except Exception:
                pass
            self._listener = None

    def update_hotkey(self, hotkey: str) -> bool:
        """Rebind to a new hotkey string."""
        self._hotkey = hotkey
        return self.start()

    def _on_activated(self) -> None:
        now = time.monotonic()
        if now - self._last_trigger < self._cooldown_seconds:
            return
        self._last_trigger = now
        self.triggered.emit()
