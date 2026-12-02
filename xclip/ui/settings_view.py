"""Settings configuration view for X-Clip."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from xclip.ui.hotkey_recorder import HotkeyRecorderButton

if TYPE_CHECKING:
    from xclip.config.settings import AppSettings


class SettingsView(QWidget):
    """Form-based settings panel for capture, hotkeys, storage, and startup."""

    settings_saved = Signal(object)
    setup_requested = Signal()
    check_updates_requested = Signal()

    def __init__(self, settings: AppSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._build_ui()
        self._load_values(settings)

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 24)
        outer.setSpacing(16)

        header = QLabel("Settings", self)
        header.setObjectName("ViewTitle")
        outer.addWidget(header)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        card = QFrame(scroll)
        card.setObjectName("SettingsCard")
        form = QFormLayout(card)
        form.setContentsMargins(20, 20, 20, 20)
        form.setSpacing(14)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        self._hotkey_btn = HotkeyRecorderButton(self._settings.hotkey, card)
        form.addRow("Save Replay Hotkey", self._hotkey_btn)

        self._duration_combo = QComboBox(card)
        for seconds in (15, 30, 60, 90, 120):
            self._duration_combo.addItem(f"{seconds} seconds", seconds)
        form.addRow("Buffer Duration", self._duration_combo)

        self._fps_combo = QComboBox(card)
        for fps in (30, 60, 120):
            self._fps_combo.addItem(f"{fps} FPS", fps)
        form.addRow("Frame Rate", self._fps_combo)

        self._resolution_combo = QComboBox(card)
        for label, value in (
            ("Native (Display)", "native"),
            ("1440p (2560x1440)", "2560x1440"),
            ("1080p (1920x1080)", "1920x1080"),
            ("720p (1280x720)", "1280x720"),
        ):
            self._resolution_combo.addItem(label, value)
        form.addRow("Resolution", self._resolution_combo)

        self._quality_combo = QComboBox(card)
        for label, value in (
            ("Low (Smallest Files)", "low"),
            ("Medium (Balanced)", "medium"),
            ("High (Recommended)", "high"),
            ("Ultra (Near Lossless)", "ultra"),
        ):
            self._quality_combo.addItem(label, value)
        form.addRow("Recording Quality", self._quality_combo)

        dir_row = QHBoxLayout()
        self._output_edit = QLineEdit(card)
        self._output_edit.setReadOnly(True)
        browse_btn = QPushButton("Browse...", card)
        browse_btn.setObjectName("SecondaryButton")
        browse_btn.clicked.connect(self._choose_output_dir)
        dir_row.addWidget(self._output_edit, 1)
        dir_row.addWidget(browse_btn)
        form.addRow("Output Folder", dir_row)

        self._osd_check = QCheckBox("Show on-screen notification when clip is saved", card)
        form.addRow("OSD Overlay", self._osd_check)

        self._audio_check = QCheckBox("Capture system desktop audio", card)
        form.addRow("Audio", self._audio_check)

        self._autostart_check = QCheckBox("Launch X-Clip automatically on system boot", card)
        form.addRow("Startup", self._autostart_check)

        self._minimized_check = QCheckBox("Start minimized to system tray", card)
        form.addRow("", self._minimized_check)

        scroll.setWidget(card)
        outer.addWidget(scroll, 1)

        footer = QHBoxLayout()
        self._status_label = QLabel("", self)
        self._status_label.setObjectName("StatusHint")
        footer.addWidget(self._status_label, 1)

        self._check_updates_btn = QPushButton("Check for Updates", self)
        self._check_updates_btn.setObjectName("SecondaryButton")
        self._check_updates_btn.clicked.connect(self.check_updates_requested.emit)
        footer.addWidget(self._check_updates_btn)

        setup_btn = QPushButton("Setup & Diagnostics", self)
        setup_btn.setObjectName("SecondaryButton")
        setup_btn.clicked.connect(self.setup_requested.emit)
        footer.addWidget(setup_btn)

        reset_btn = QPushButton("Discard Changes", self)
        reset_btn.setObjectName("SecondaryButton")
        reset_btn.clicked.connect(lambda: self._load_values(self._settings))
        footer.addWidget(reset_btn)

        save_btn = QPushButton("Save Settings", self)
        save_btn.setObjectName("PrimaryButton")
        save_btn.clicked.connect(self._on_save)
        footer.addWidget(save_btn)

        outer.addLayout(footer)

    def set_update_status(self, message: str, busy: bool = False) -> None:
        self._status_label.setText(message)
        self._check_updates_btn.setEnabled(not busy)

    def _load_values(self, settings: AppSettings) -> None:
        self._hotkey_btn.set_hotkey(settings.hotkey)
        self._select_combo_data(self._duration_combo, settings.duration_seconds)
        self._select_combo_data(self._fps_combo, settings.fps)
        self._select_combo_data(self._resolution_combo, settings.resolution)
        self._select_combo_data(self._quality_combo, settings.quality)
        self._output_edit.setText(str(settings.output_dir))
        self._osd_check.setChecked(settings.show_osd)
        self._audio_check.setChecked(settings.capture_audio)
        self._autostart_check.setChecked(settings.autostart)
        self._minimized_check.setChecked(settings.start_minimized)
        self._status_label.setText("")

    def set_settings(self, settings: AppSettings) -> None:
        if self._settings == settings:
            return
        self._settings = settings
        self._load_values(settings)

    @staticmethod
    def _select_combo_data(combo: QComboBox, target: object) -> None:
        idx = combo.findData(target)
        if idx >= 0:
            combo.setCurrentIndex(idx)

    def _choose_output_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self, "Select Clips Output Directory", self._output_edit.text()
        )
        if chosen:
            self._output_edit.setText(chosen)

    def _on_save(self) -> None:
        updated = replace(
            self._settings,
            hotkey=self._hotkey_btn.hotkey,
            duration_seconds=int(self._duration_combo.currentData()),
            fps=int(self._fps_combo.currentData()),
            resolution=str(self._resolution_combo.currentData()),
            quality=str(self._quality_combo.currentData()),
            output_dir=Path(self._output_edit.text()),
            show_osd=self._osd_check.isChecked(),
            capture_audio=self._audio_check.isChecked(),
            autostart=self._autostart_check.isChecked(),
            start_minimized=self._minimized_check.isChecked(),
        )
        self._settings = updated
        self._status_label.setText("Settings saved.")
        self.settings_saved.emit(updated)
