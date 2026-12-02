"""System tray icon and quick-action menu for X-Clip."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon, QWidget


def build_tray_icon(active: bool = True) -> QIcon:
    """Render a crisp vector-like tray badge icon without external image assets."""
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor("#2563EB"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(4, 4, 56, 56, 14, 14)

    # Inner status dot indicates whether the replay buffer is live.
    painter.setBrush(QColor("#4ADE80") if active else QColor("#9CA3AF"))
    painter.drawEllipse(20, 20, 24, 24)
    painter.end()
    return QIcon(pixmap)


class TrayController(QSystemTrayIcon):
    """System tray integration for background replay control."""

    open_dashboard_requested = Signal()
    save_clip_requested = Signal()
    toggle_buffer_requested = Signal(bool)
    open_settings_requested = Signal()
    quit_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(build_tray_icon(True), parent)
        self._buffer_active = True
        self.setToolTip("X-Clip — Instant Replay Active")

        menu = QMenu(parent)
        self._open_action = QAction("Open Dashboard", menu)
        self._save_action = QAction("Save Replay Clip", menu)
        self._toggle_action = QAction("Pause Buffer", menu)
        self._settings_action = QAction("Settings", menu)
        self._quit_action = QAction("Quit X-Clip", menu)

        menu.addAction(self._open_action)
        menu.addAction(self._save_action)
        menu.addAction(self._toggle_action)
        menu.addSeparator()
        menu.addAction(self._settings_action)
        menu.addSeparator()
        menu.addAction(self._quit_action)
        self.setContextMenu(menu)

        self._open_action.triggered.connect(self.open_dashboard_requested.emit)
        self._save_action.triggered.connect(self.save_clip_requested.emit)
        self._toggle_action.triggered.connect(
            lambda: self.toggle_buffer_requested.emit(not self._buffer_active)
        )
        self._settings_action.triggered.connect(self.open_settings_requested.emit)
        self._quit_action.triggered.connect(self.quit_requested.emit)
        self.activated.connect(self._on_activated)

    def set_buffer_active(self, active: bool) -> None:
        self._buffer_active = active
        self.setIcon(build_tray_icon(active))
        self._toggle_action.setText("Pause Buffer" if active else "Resume Buffer")
        self._save_action.setEnabled(active)
        self.setToolTip(
            "X-Clip — Instant Replay Active" if active else "X-Clip — Buffer Paused"
        )

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.open_dashboard_requested.emit()
