"""First-run configuration and platform readiness checklist."""

from __future__ import annotations

import os
import sys
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from xclip.config.settings import AppSettings
from xclip.input.hotkey import to_pynput_hotkey
from xclip.ui.hotkey_recorder import HotkeyRecorderButton
from xclip.utils.diagnostics import ToolStatus, check_media_tools


class SetupWizard(QDialog):
    """Configure the replay hotkey, clip length, storage, and startup behavior."""

    def __init__(self, settings: AppSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._result_settings: AppSettings | None = None
        self.setWindowTitle("X-Clip Setup")
        self.setMinimumWidth(600)
        self.setModal(True)
        self._build_ui()
        self._refresh_diagnostics()

    @property
    def result_settings(self) -> AppSettings | None:
        return self._result_settings

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(14)

        title = QLabel("Set up X-Clip", self)
        title.setObjectName("ViewTitle")
        layout.addWidget(title)

        description = QLabel(
            "Choose how to save instant replays. X-Clip records a rolling buffer "
            "while it is running; the default shortcut saves the previous 30 seconds.",
            self,
        )
        description.setWordWrap(True)
        layout.addWidget(description)

        readiness = QFrame(self)
        readiness.setObjectName("SettingsCard")
        readiness_layout = QVBoxLayout(readiness)
        readiness_layout.setContentsMargins(16, 14, 16, 14)
        readiness_layout.setSpacing(8)
        readiness_title = QLabel("Capture readiness", readiness)
        readiness_title.setStyleSheet("font-weight: 600;")
        readiness_layout.addWidget(readiness_title)
        self._diagnostics_label = QLabel("Checking FFmpeg and FFprobe...", readiness)
        self._diagnostics_label.setWordWrap(True)
        readiness_layout.addWidget(self._diagnostics_label)
        diagnostics_buttons = QHBoxLayout()
        refresh_btn = QPushButton("Check again", readiness)
        refresh_btn.setObjectName("SecondaryButton")
        refresh_btn.clicked.connect(self._refresh_diagnostics)
        download_btn = QPushButton("FFmpeg installation help", readiness)
        download_btn.setObjectName("SecondaryButton")
        download_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("https://ffmpeg.org/download.html"))
        )
        diagnostics_buttons.addWidget(refresh_btn)
        diagnostics_buttons.addWidget(download_btn)
        readiness_layout.addLayout(diagnostics_buttons)
        layout.addWidget(readiness)

        capture_card = QFrame(self)
        capture_card.setObjectName("SettingsCard")
        capture_form = QFormLayout(capture_card)
        capture_form.setContentsMargins(16, 14, 16, 14)
        capture_form.setSpacing(12)
        self._hotkey_btn = HotkeyRecorderButton(self._settings.hotkey, capture_card)
        capture_form.addRow("Save replay shortcut", self._hotkey_btn)
        shortcut_hint = QLabel(
            "Alt+F10 is the default. Choose a combination not used by other apps; "
            "X-Clip cannot guarantee a shortcut is conflict-free.",
            capture_card,
        )
        shortcut_hint.setWordWrap(True)
        capture_form.addRow("", shortcut_hint)
        self._duration_combo = QComboBox(capture_card)
        for seconds in (15, 30, 60, 90, 120):
            self._duration_combo.addItem(f"Last {seconds} seconds", seconds)
        self._select_combo_data(self._duration_combo, self._settings.duration_seconds)
        capture_form.addRow("Replay length", self._duration_combo)
        self._audio_check = QCheckBox(
            "Capture system audio when a loopback device is available", capture_card
        )
        self._audio_check.setChecked(self._settings.capture_audio)
        if sys.platform.startswith("linux"):
            self._audio_check.setEnabled(False)
            self._audio_check.setToolTip("System audio loopback is not supported on Linux.")
        capture_form.addRow("Audio", self._audio_check)
        self._output_edit = QLineEdit(str(self._settings.output_dir), capture_card)
        self._output_edit.setReadOnly(True)
        folder_row = QHBoxLayout()
        folder_row.addWidget(self._output_edit, 1)
        browse_btn = QPushButton("Browse...", capture_card)
        browse_btn.setObjectName("SecondaryButton")
        browse_btn.clicked.connect(self._choose_output_dir)
        folder_row.addWidget(browse_btn)
        capture_form.addRow("Save clips to", folder_row)
        layout.addWidget(capture_card)

        background_card = QFrame(self)
        background_card.setObjectName("SettingsCard")
        background_layout = QVBoxLayout(background_card)
        background_layout.setContentsMargins(16, 14, 16, 14)
        self._autostart_check = QCheckBox(
            "Launch X-Clip when I sign in", background_card
        )
        self._autostart_check.setChecked(self._settings.autostart)
        background_layout.addWidget(self._autostart_check)
        self._minimized_check = QCheckBox(
            "Start minimized in the system tray", background_card
        )
        self._minimized_check.setChecked(self._settings.start_minimized)
        background_layout.addWidget(self._minimized_check)
        self._platform_help = QLabel(self._platform_instructions(), background_card)
        self._platform_help.setWordWrap(True)
        background_layout.addWidget(self._platform_help)
        if sys.platform == "darwin":
            permissions_btn = QPushButton("Open macOS Privacy & Security", background_card)
            permissions_btn.setObjectName("SecondaryButton")
            permissions_btn.clicked.connect(self._open_macos_privacy_settings)
            background_layout.addWidget(permissions_btn)
        layout.addWidget(background_card)

        footer = QHBoxLayout()
        footer.addStretch(1)
        cancel_btn = QPushButton("Cancel", self)
        cancel_btn.setObjectName("SecondaryButton")
        cancel_btn.clicked.connect(self.reject)
        start_btn = QPushButton("Save and start", self)
        start_btn.setObjectName("PrimaryButton")
        start_btn.clicked.connect(self._save_and_accept)
        footer.addWidget(cancel_btn)
        footer.addWidget(start_btn)
        layout.addLayout(footer)

    @staticmethod
    def _select_combo_data(combo: QComboBox, target: object) -> None:
        index = combo.findData(target)
        if index >= 0:
            combo.setCurrentIndex(index)

    def _refresh_diagnostics(self) -> None:
        ffmpeg, ffprobe = check_media_tools()
        self._diagnostics_label.setText(
            f"{self._format_tool_status(ffmpeg)}\n{self._format_tool_status(ffprobe)}"
        )

    @staticmethod
    def _format_tool_status(status: ToolStatus) -> str:
        if status.available:
            return f"Ready: {status.version}"
        return f"Missing or unavailable: {status.name} ({status.error or 'not found'})"

    @staticmethod
    def _platform_instructions() -> str:
        if sys.platform == "win32":
            return (
                "X-Clip keeps recording in the system tray after you close its window. "
                "Windows does not require a separate background permission. "
                "The global shortcut may be blocked by another app or system policy."
            )
        if sys.platform == "darwin":
            return (
                "Allow Screen Recording and Accessibility/Input Monitoring for X-Clip "
                "in System Settings > Privacy & Security. macOS controls these permissions."
            )
        if sys.platform.startswith("linux"):
            if "WAYLAND_DISPLAY" in os.environ:
                return (
                    "This session is Wayland. X-Clip currently requires an X11 session "
                    "for screen capture and global shortcuts."
                )
            return (
                "Linux screen capture and global shortcuts require an X11 session. "
                "Wayland is not supported. Launch-on-login uses your desktop's XDG autostart."
            )
        return "Background capture and global shortcuts depend on your operating system."

    def _choose_output_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self, "Select Clips Output Directory", self._output_edit.text()
        )
        if chosen:
            self._output_edit.setText(chosen)

    def _save_and_accept(self) -> None:
        hotkey = self._hotkey_btn.hotkey
        try:
            to_pynput_hotkey(hotkey)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid shortcut", str(exc))
            return

        ffmpeg, ffprobe = check_media_tools()
        if not ffmpeg.available or not ffprobe.available:
            missing = [
                status.name
                for status in (ffmpeg, ffprobe)
                if not status.available
            ]
            answer = QMessageBox.question(
                self,
                "Media tools required",
                f"{', '.join(missing)} must be installed before clips can be recorded. "
                "Continue setup anyway?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return

        self._result_settings = replace(
            self._settings,
            setup_completed=True,
            hotkey=hotkey,
            duration_seconds=int(self._duration_combo.currentData()),
            output_dir=Path(self._output_edit.text()),
            capture_audio=self._audio_check.isChecked(),
            autostart=self._autostart_check.isChecked(),
            start_minimized=self._minimized_check.isChecked(),
        )
        self.accept()

    @staticmethod
    def _open_macos_privacy_settings() -> None:
        QDesktopServices.openUrl(
            QUrl("x-apple.systempreferences:com.apple.preference.security?Privacy")
        )
