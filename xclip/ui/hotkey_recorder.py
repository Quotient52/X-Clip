"""Reusable button for recording a keyboard shortcut."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QPushButton, QWidget


class HotkeyRecorderButton(QPushButton):
    """Capture a key combination from the next keyboard event."""

    hotkey_changed = Signal(str)

    def __init__(self, initial_hotkey: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._hotkey = initial_hotkey
        self._recording = False
        self.setObjectName("SecondaryButton")
        self._refresh_label()
        self.clicked.connect(self._start_recording)

    @property
    def hotkey(self) -> str:
        return self._hotkey

    def set_hotkey(self, hotkey: str) -> None:
        self._hotkey = hotkey
        self._recording = False
        self._refresh_label()

    def _start_recording(self) -> None:
        self._recording = True
        self.setText("Press key combination... (Esc to cancel)")
        self.setFocus(Qt.FocusReason.MouseFocusReason)

    def _refresh_label(self) -> None:
        self.setText(self._hotkey.upper() if self._hotkey else "Click to bind")

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if not self._recording:
            super().keyPressEvent(event)
            return

        key = event.key()
        if key == Qt.Key.Key_Escape:
            self._recording = False
            self._refresh_label()
            return

        modifier_keys = {
            Qt.Key.Key_Control,
            Qt.Key.Key_Shift,
            Qt.Key.Key_Alt,
            Qt.Key.Key_Meta,
        }
        if key in modifier_keys:
            return

        parts: list[str] = []
        mods = event.modifiers()
        if mods & Qt.KeyboardModifier.ControlModifier:
            parts.append("ctrl")
        if mods & Qt.KeyboardModifier.AltModifier:
            parts.append("alt")
        if mods & Qt.KeyboardModifier.ShiftModifier:
            parts.append("shift")
        if mods & Qt.KeyboardModifier.MetaModifier:
            parts.append("cmd")

        key_name = self._qt_key_to_name(key, event.text())
        if not key_name:
            return
        parts.append(key_name)

        self._hotkey = "+".join(parts)
        self._recording = False
        self._refresh_label()
        self.hotkey_changed.emit(self._hotkey)

    @staticmethod
    def _qt_key_to_name(key: int, text: str) -> str:
        if Qt.Key.Key_F1 <= key <= Qt.Key.Key_F24:
            return f"f{key - Qt.Key.Key_F1 + 1}"
        if text and text.isalnum():
            return text.lower()
        special = {
            Qt.Key.Key_Space: "space",
            Qt.Key.Key_Return: "enter",
            Qt.Key.Key_Tab: "tab",
            Qt.Key.Key_Insert: "insert",
            Qt.Key.Key_Delete: "delete",
            Qt.Key.Key_Home: "home",
            Qt.Key.Key_End: "end",
        }
        return special.get(Qt.Key(key), "")
