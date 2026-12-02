"""Main dashboard window for X-Clip."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, Signal
from PySide6.QtGui import QCloseEvent, QIcon, QPixmap, QShowEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from xclip.ui.clips_view import ClipsView
from xclip.ui.settings_view import SettingsView
from xclip.utils.paths import get_logo_path

if TYPE_CHECKING:
    from xclip.config.settings import AppSettings


class MainWindow(QMainWindow):
    """Primary desktop dashboard hosting the clips library and settings views."""

    save_clip_requested = Signal()
    buffer_toggled = Signal(bool)
    settings_changed = Signal(object)
    setup_requested = Signal()
    check_updates_requested = Signal()

    def __init__(self, settings: AppSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._allow_quit = False
        self._buffer_active = True
        self._has_animated_first_show = False
        self._window_animation: QPropertyAnimation | None = None
        self._page_animation: QPropertyAnimation | None = None
        self._animated_page: QWidget | None = None
        self._page_effect: QGraphicsOpacityEffect | None = None

        self.setWindowTitle("X-Clip")
        logo_path = get_logo_path()
        if logo_path.is_file():
            self.setWindowIcon(QIcon(str(logo_path)))
        self.setMinimumSize(960, 620)
        self.resize(1100, 700)

        self._build_ui()
        self._connect_signals()
        self.set_buffer_state(True)

    def _build_ui(self) -> None:
        root = QWidget(self)
        root.setObjectName("RootContainer")
        self.setCentralWidget(root)

        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_sidebar())

        self._stack = QStackedWidget(self)
        self._stack.setObjectName("MainStack")
        self._clips_view = ClipsView(self._settings.output_dir, self)
        self._settings_view = SettingsView(self._settings, self)
        self._stack.addWidget(self._clips_view)
        self._stack.addWidget(self._settings_view)
        layout.addWidget(self._stack, 1)

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame(self)
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(230)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 20, 16, 16)
        layout.setSpacing(10)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)

        logo = QLabel(sidebar)
        logo.setObjectName("BrandIcon")
        logo.setFixedSize(40, 40)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_path = get_logo_path()
        if logo_path.is_file():
            pixmap = QPixmap(str(logo_path))
            if not pixmap.isNull():
                logo.setPixmap(
                    pixmap.scaled(
                        40,
                        40,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
        brand_row.addWidget(logo)

        brand_text = QVBoxLayout()
        brand_text.setSpacing(1)
        brand = QLabel("X-Clip", sidebar)
        brand.setObjectName("BrandTitle")
        subtitle = QLabel("Instant Replay", sidebar)
        subtitle.setObjectName("BrandSubtitle")
        brand_text.addWidget(brand)
        brand_text.addWidget(subtitle)
        brand_row.addLayout(brand_text)
        brand_row.addStretch(1)
        layout.addLayout(brand_row)

        layout.addSpacing(8)

        # Navigation buttons grouped exclusively so one tab is always active.
        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)

        self._clips_btn = QPushButton("Clips", sidebar)
        self._clips_btn.setObjectName("NavButton")
        self._clips_btn.setCheckable(True)
        self._clips_btn.setChecked(True)

        self._settings_btn = QPushButton("Settings", sidebar)
        self._settings_btn.setObjectName("NavButton")
        self._settings_btn.setCheckable(True)

        self._nav_group.addButton(self._clips_btn, 0)
        self._nav_group.addButton(self._settings_btn, 1)
        layout.addWidget(self._clips_btn)
        layout.addWidget(self._settings_btn)

        layout.addStretch(1)

        # Live buffer status card at the bottom of the sidebar.
        status_card = QFrame(sidebar)
        status_card.setObjectName("StatusCard")
        card_layout = QVBoxLayout(status_card)
        card_layout.setContentsMargins(12, 12, 12, 12)
        card_layout.setSpacing(8)

        self._status_pill = QLabel("Buffer Active", status_card)
        self._status_pill.setObjectName("StatusPill")
        self._status_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(self._status_pill)

        self._hotkey_hint = QLabel(
            f"Hotkey: {self._settings.hotkey.upper()}", status_card
        )
        self._hotkey_hint.setObjectName("HotkeyHint")
        self._hotkey_hint.setWordWrap(True)
        card_layout.addWidget(self._hotkey_hint)

        self._save_btn = QPushButton("Save Clip Now", status_card)
        self._save_btn.setObjectName("PrimaryButton")
        card_layout.addWidget(self._save_btn)

        self._toggle_btn = QPushButton("Pause Buffer", status_card)
        self._toggle_btn.setObjectName("SecondaryButton")
        card_layout.addWidget(self._toggle_btn)

        layout.addWidget(status_card)
        return sidebar

    def _connect_signals(self) -> None:
        self._nav_group.idClicked.connect(self._show_page)
        self._save_btn.clicked.connect(self.save_clip_requested.emit)
        self._toggle_btn.clicked.connect(self._on_toggle_clicked)
        self._settings_view.settings_saved.connect(self._on_settings_saved)
        self._settings_view.setup_requested.connect(self.setup_requested.emit)
        self._settings_view.check_updates_requested.connect(
            self.check_updates_requested.emit
        )

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if self._has_animated_first_show:
            return
        self._has_animated_first_show = True
        self.setWindowOpacity(0.0)
        self._window_animation = QPropertyAnimation(self, b"windowOpacity", self)
        self._window_animation.setDuration(240)
        self._window_animation.setStartValue(0.0)
        self._window_animation.setEndValue(1.0)
        self._window_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._window_animation.start()

    def _show_page(self, index: int) -> None:
        if self._stack.currentIndex() == index:
            return
        self._clear_page_animation()
        self._stack.setCurrentIndex(index)

        page = self._stack.currentWidget()
        effect = QGraphicsOpacityEffect(page)
        page.setGraphicsEffect(effect)
        effect.setOpacity(0.72)

        animation = QPropertyAnimation(effect, b"opacity", self)
        animation.setDuration(190)
        animation.setStartValue(0.72)
        animation.setEndValue(1.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.finished.connect(self._clear_page_animation)
        self._animated_page = page
        self._page_effect = effect
        self._page_animation = animation
        animation.start()

    def _clear_page_animation(self) -> None:
        if self._page_animation is not None:
            animation = self._page_animation
            self._page_animation = None
            animation.stop()
            animation.deleteLater()
        if (
            self._animated_page is not None
            and self._animated_page.graphicsEffect() is self._page_effect
        ):
            self._animated_page.setGraphicsEffect(None)
        self._animated_page = None
        self._page_effect = None

    def _on_toggle_clicked(self) -> None:
        self.buffer_toggled.emit(not self._buffer_active)

    def _on_settings_saved(self, new_settings: AppSettings) -> None:
        self.update_settings(new_settings)
        self.settings_changed.emit(new_settings)

    def set_buffer_state(self, active: bool, detail: str = "") -> None:
        """Update the sidebar status pill and toggle button state."""
        self._buffer_active = active
        if detail:
            self._status_pill.setText(detail)
        else:
            self._status_pill.setText("Buffer Active" if active else "Buffer Paused")

        self._status_pill.setProperty("active", active)
        self._status_pill.style().unpolish(self._status_pill)
        self._status_pill.style().polish(self._status_pill)

        self._toggle_btn.setText("Pause Buffer" if active else "Resume Buffer")
        self._save_btn.setEnabled(active)

    def update_settings(self, settings: AppSettings) -> None:
        """Propagate updated settings to child views and sidebar indicators."""
        self._settings = settings
        self._hotkey_hint.setText(f"Hotkey: {settings.hotkey.upper()}")
        self._clips_view.set_clips_directory(settings.output_dir)
        self._settings_view.set_settings(settings)

    def set_update_status(self, message: str, busy: bool = False) -> None:
        self._settings_view.set_update_status(message, busy)

    def refresh_clips(self) -> None:
        """Reload the clips grid after a new replay is saved."""
        self._clips_view.refresh()

    def show_clips_tab(self) -> None:
        """Focus the Clips view and bring the dashboard to the foreground."""
        self._clips_btn.setChecked(True)
        self._show_page(0)
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def show_settings_tab(self) -> None:
        """Focus the Settings view and bring the dashboard to the foreground."""
        self._settings_btn.setChecked(True)
        self._show_page(1)
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def prepare_quit(self) -> None:
        """Allow the next closeEvent to terminate the window instead of hiding."""
        self._allow_quit = True

    def closeEvent(self, event: QCloseEvent) -> None:
        # Keep the background replay service alive in the tray on window close.
        if not self._allow_quit:
            event.ignore()
            self.hide()
            return
        super().closeEvent(event)
