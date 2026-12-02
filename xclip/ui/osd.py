"""Non-intrusive, click-through on-screen display (OSD) notification."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget


class OsdOverlay(QWidget):
    """Frameless toast overlay that never steals focus from fullscreen games."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutFocus, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self._build_ui()

        self._dismiss_timer = QTimer(self)
        self._dismiss_timer.setSingleShot(True)
        self._dismiss_timer.timeout.connect(self._fade_out)

        self._anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.finished.connect(self._on_anim_finished)
        self._hiding = False

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        card = QFrame(self)
        card.setStyleSheet(
            """
            QFrame {
                background-color: rgba(18, 22, 31, 232);
                border: 1px solid rgba(59, 130, 246, 170);
                border-radius: 12px;
            }
            """
        )
        row = QHBoxLayout(card)
        row.setContentsMargins(16, 12, 18, 12)
        row.setSpacing(12)

        dot = QLabel("●", card)
        dot.setStyleSheet("color: #4ADE80; font-size: 16px; background: transparent;")
        row.addWidget(dot)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        self._title = QLabel("Clip Saved!", card)
        self._title.setStyleSheet(
            "color: #FFFFFF; font-weight: 700; font-size: 14px; background: transparent;"
        )
        self._subtitle = QLabel("", card)
        self._subtitle.setStyleSheet(
            "color: #9CA3AF; font-size: 11px; background: transparent;"
        )
        text_col.addWidget(self._title)
        text_col.addWidget(self._subtitle)
        row.addLayout(text_col)

        outer.addWidget(card)

    def show_toast(
        self, title: str = "Clip Saved!", subtitle: str = "", duration_ms: int = 2400
    ) -> None:
        """Display the notification near the top-right corner without stealing focus."""
        self._title.setText(title)
        self._subtitle.setText(subtitle)
        self._subtitle.setVisible(bool(subtitle))
        self.adjustSize()

        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            geom = screen.availableGeometry()
            x = geom.right() - self.width() - 24
            y = geom.top() + 24
            self.move(x, y)

        self._hiding = False
        self._anim.stop()
        self.setWindowOpacity(0.0)
        self.show()

        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()
        self._dismiss_timer.start(duration_ms)

    def _fade_out(self) -> None:
        self._hiding = True
        self._anim.stop()
        self._anim.setStartValue(self.windowOpacity())
        self._anim.setEndValue(0.0)
        self._anim.start()

    def _on_anim_finished(self) -> None:
        if self._hiding:
            self.hide()
