"""Tests for dashboard branding and navigation animation."""

from __future__ import annotations

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from xclip.config.settings import AppSettings
from xclip.ui.main_window import MainWindow


def test_main_window_shows_logo_and_animates_page_changes(tmp_path) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(AppSettings(output_dir=tmp_path))

    assert not window.windowIcon().isNull()

    window.show()
    app.processEvents()
    assert window._window_animation is not None

    window._settings_btn.click()
    assert window._stack.currentIndex() == 1
    assert window._page_animation is not None
    assert window._page_animation.duration() == 190

    QTest.qWait(280)
    assert window.windowOpacity() == 1.0
    assert window._page_animation is None
    assert window._settings_view.graphicsEffect() is None

    window.close()
    app.processEvents()
