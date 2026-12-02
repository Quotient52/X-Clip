"""Tests for first-run setup behavior."""

from __future__ import annotations

from PySide6.QtWidgets import QApplication, QDialog

from xclip.config.settings import AppSettings
from xclip.ui.setup_wizard import SetupWizard
from xclip.utils.diagnostics import ToolStatus


def test_setup_saves_selected_hotkey_duration_and_background_options(monkeypatch) -> None:
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setattr(
        "xclip.ui.setup_wizard.check_media_tools",
        lambda: (
            ToolStatus("ffmpeg", "ffmpeg", "ffmpeg version test"),
            ToolStatus("ffprobe", "ffprobe", "ffprobe version test"),
        ),
    )
    app = QApplication.instance() or QApplication([])
    wizard = SetupWizard(AppSettings())
    wizard._duration_combo.setCurrentIndex(wizard._duration_combo.findData(60))
    wizard._autostart_check.setChecked(True)
    wizard._minimized_check.setChecked(True)

    wizard._save_and_accept()

    assert wizard.result() == QDialog.DialogCode.Accepted
    assert wizard.result_settings is not None
    assert wizard.result_settings.setup_completed
    assert wizard.result_settings.duration_seconds == 60
    assert wizard.result_settings.hotkey == "alt+f10"
    assert wizard.result_settings.autostart
    assert wizard.result_settings.start_minimized
    wizard.close()
    app.quit()
