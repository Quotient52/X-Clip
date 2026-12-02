"""Application lifecycle orchestration for X-Clip."""

from __future__ import annotations

import logging
import sys
import threading
from dataclasses import replace
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QLockFile, QObject, QThreadPool, QRunnable, QTimer, Signal
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from xclip.capture.clip_saver import ClipSaver
from xclip.capture.replay_buffer import ReplayBuffer
from xclip.config.autostart import set_autostart
from xclip.config.settings import AppSettings, load_settings, save_settings
from xclip.input.hotkey import HotkeyManager
from xclip.ui.main_window import MainWindow
from xclip.ui.osd import OsdOverlay
from xclip.ui.setup_wizard import SetupWizard
from xclip.ui.theme import DARK_STYLESHEET
from xclip.ui.tray import TrayController
from xclip.utils.logging_setup import configure_logging
from xclip.utils.paths import get_config_dir
from xclip.utils.updater import (
    UpdateError,
    UpdateInfo,
    check_for_updates,
    download_update,
    launch_update_installer,
)

logger = logging.getLogger("xclip.app")


class _WorkerSignals(QObject):
    saved = Signal(str)
    failed = Signal(str)
    buffer_state = Signal(bool, str)


class _SaveClipTask(QRunnable):
    def __init__(self, saver: ClipSaver, signals: _WorkerSignals) -> None:
        super().__init__()
        self._saver = saver
        self._signals = signals

    def run(self) -> None:
        try:
            clip_path = self._saver.save_replay()
            self._signals.saved.emit(str(clip_path))
        except Exception as exc:
            logger.error("Clip save failed: %s", exc)
            self._signals.failed.emit(str(exc))


class _UpdateSignals(QObject):
    succeeded = Signal(object)
    failed = Signal(str)


class _UpdateTask(QRunnable):
    def __init__(
        self, action: Callable[[], object], signals: _UpdateSignals
    ) -> None:
        super().__init__()
        self._action = action
        self._signals = signals

    def run(self) -> None:
        try:
            result = self._action()
        except UpdateError as exc:
            self._signals.failed.emit(str(exc))
        else:
            self._signals.succeeded.emit(result)


class XClipController(QObject):
    """Connects settings, replay buffer, hotkeys, OSD, tray, and dashboard UI."""

    def __init__(
        self,
        app: QApplication,
        start_minimized: bool = False,
        settings: AppSettings | None = None,
    ) -> None:
        super().__init__(app)
        self._app = app
        self._settings = settings or load_settings()
        self._saving_lock = threading.Lock()
        self._signals = _WorkerSignals(self)
        self._update_signals = _UpdateSignals(self)
        self._update_job: str | None = None
        self._manual_update_check = False

        self._buffer = ReplayBuffer(
            self._settings,
            on_state_changed=lambda active, detail: self._signals.buffer_state.emit(
                active, detail
            ),
        )
        self._saver = ClipSaver(
            self._buffer,
            self._settings.output_dir,
            self._settings.duration_seconds,
        )
        self._hotkey = HotkeyManager(self._settings.hotkey, parent=self)
        self._osd = OsdOverlay()
        self._window = MainWindow(self._settings)
        self._tray = TrayController(self._window)

        self._wire_signals()
        self._tray.show()
        if not self._hotkey.start():
            QTimer.singleShot(
                0,
                lambda: QMessageBox.warning(
                    self._window,
                    "Shortcut unavailable",
                    "X-Clip could not register the global shortcut. Check the selected "
                    "shortcut and your operating-system permissions in Settings.",
                ),
            )
        self._buffer.start()

        if not (start_minimized or self._settings.start_minimized):
            self._window.show()
        QTimer.singleShot(5000, self._check_for_updates)

    def _wire_signals(self) -> None:
        self._signals.saved.connect(self._on_clip_saved)
        self._signals.failed.connect(self._on_clip_failed)
        self._signals.buffer_state.connect(self._on_buffer_state)
        self._update_signals.succeeded.connect(self._on_update_task_succeeded)
        self._update_signals.failed.connect(self._on_update_task_failed)

        self._hotkey.triggered.connect(self.save_clip)

        self._window.save_clip_requested.connect(self.save_clip)
        self._window.buffer_toggled.connect(self._set_buffer_running)
        self._window.settings_changed.connect(self._apply_settings)
        self._window.check_updates_requested.connect(
            lambda: self._check_for_updates(manual=True)
        )

        self._tray.open_dashboard_requested.connect(self._window.show_clips_tab)
        self._tray.open_settings_requested.connect(self._window.show_settings_tab)
        self._window.setup_requested.connect(self._open_setup_wizard)
        self._tray.save_clip_requested.connect(self.save_clip)
        self._tray.toggle_buffer_requested.connect(self._set_buffer_running)
        self._tray.quit_requested.connect(self.shutdown)

        self._app.aboutToQuit.connect(self._cleanup)

    def _check_for_updates(self, manual: bool = False) -> None:
        if self._update_job is not None:
            if manual:
                QMessageBox.information(
                    self._window, "Updates", "An update check is already running."
                )
            return
        self._update_job = "check"
        self._manual_update_check = manual
        self._window.set_update_status("Checking for updates...", busy=True)
        QThreadPool.globalInstance().start(
            _UpdateTask(check_for_updates, self._update_signals)
        )

    def _on_update_task_succeeded(self, result: object) -> None:
        job = self._update_job
        self._update_job = None
        if job == "check":
            if result is None:
                self._window.set_update_status("X-Clip is up to date.")
                if self._manual_update_check:
                    QMessageBox.information(
                        self._window, "Updates", "You are using the latest version."
                    )
                self._manual_update_check = False
                return
            if not isinstance(result, UpdateInfo):
                self._on_update_task_failed("GitHub returned invalid update data.")
                return
            self._offer_update(result)
            return

        if job == "download":
            if not isinstance(result, Path):
                self._on_update_task_failed(
                    "The updater returned an invalid installer path."
                )
                return
            try:
                launch_update_installer(result)
            except UpdateError as exc:
                self._window.set_update_status(f"Could not open installer: {exc}")
                QMessageBox.warning(self._window, "Update failed", str(exc))
                return
            self._window.set_update_status(
                "Installer opened. Complete the update there."
            )
            self.shutdown()

    def _on_update_task_failed(self, reason: str) -> None:
        job = self._update_job
        self._update_job = None
        self._window.set_update_status(f"Update failed: {reason}")
        if job == "download" or self._manual_update_check:
            QMessageBox.warning(self._window, "Update failed", reason)
        self._manual_update_check = False

    def _offer_update(self, update: UpdateInfo) -> None:
        self._window.set_update_status(f"Version {update.version} is available.")
        answer = QMessageBox.question(
            self._window,
            "X-Clip update available",
            f"Version {update.version} is available. Download and open its verified "
            "installer now?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        self._manual_update_check = False
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._update_job = "download"
        self._window.set_update_status(
            f"Downloading and verifying version {update.version}...", busy=True
        )
        QThreadPool.globalInstance().start(
            _UpdateTask(lambda: download_update(update), self._update_signals)
        )

    def save_clip(self) -> None:
        """Queue a non-blocking clip save on the Qt thread pool."""
        if not self._buffer.is_running:
            return
        if not self._saving_lock.acquire(blocking=False):
            return
        task = _SaveClipTask(self._saver, self._signals)
        QThreadPool.globalInstance().start(task)

    def _on_clip_saved(self, clip_path_str: str) -> None:
        self._saving_lock.release()
        self._window.refresh_clips()
        if self._settings.show_osd:
            self._osd.show_toast("Clip Saved!", f"Saved {Path(clip_path_str).name}")

    def _on_clip_failed(self, reason: str) -> None:
        if self._saving_lock.locked():
            self._saving_lock.release()
        if self._settings.show_osd:
            self._osd.show_toast("Clip Failed", reason)

    def _on_buffer_state(self, active: bool, detail: str) -> None:
        self._window.set_buffer_state(active, detail)
        self._tray.set_buffer_active(active)

    def _set_buffer_running(self, run: bool) -> None:
        if run:
            self._buffer.start()
        else:
            self._buffer.stop()

    def _apply_settings(self, new_settings: AppSettings) -> None:
        prev = self._settings

        if new_settings.hotkey != prev.hotkey:
            if not self._hotkey.update_hotkey(new_settings.hotkey):
                QMessageBox.warning(
                    self._window,
                    "Shortcut unavailable",
                    "X-Clip could not register that shortcut. The previous shortcut was restored.",
                )
                self._hotkey.update_hotkey(prev.hotkey)
                new_settings = replace(new_settings, hotkey=prev.hotkey)

        if new_settings.autostart != prev.autostart:
            if not set_autostart(new_settings.autostart):
                QMessageBox.warning(
                    self._window,
                    "Startup setting failed",
                    "X-Clip could not update the launch-on-login setting. The previous value was restored.",
                )
                new_settings = replace(new_settings, autostart=prev.autostart)

        self._settings = new_settings
        save_settings(new_settings)
        self._window.update_settings(new_settings)

        self._saver.update_config(new_settings.output_dir, new_settings.duration_seconds)

        capture_changed = (
            new_settings.fps != prev.fps
            or new_settings.resolution != prev.resolution
            or new_settings.quality != prev.quality
            or new_settings.capture_audio != prev.capture_audio
            or new_settings.duration_seconds != prev.duration_seconds
        )
        if capture_changed:
            self._buffer.reconfigure(new_settings)

    def _open_setup_wizard(self) -> None:
        wizard = SetupWizard(self._settings, self._window)
        if wizard.exec() == QDialog.DialogCode.Accepted and wizard.result_settings:
            self._apply_settings(wizard.result_settings)

    def shutdown(self) -> None:
        self._window.prepare_quit()
        self._app.quit()

    def _cleanup(self) -> None:
        self._hotkey.stop()
        self._buffer.stop()
        self._tray.hide()


def run_app(start_minimized: bool = False, debug: bool = False) -> int:
    """Initialize Qt, enforce single instance, and start the event loop."""
    configure_logging(logging.DEBUG if debug else logging.INFO)

    app = QApplication(sys.argv)
    app.setApplicationName("X-Clip")
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(DARK_STYLESHEET)

    lock = QLockFile(str(get_config_dir() / "xclip.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        logger.info("Another X-Clip instance is already running.")
        return 0

    settings = load_settings()
    if not settings.setup_completed and not (
        start_minimized or settings.start_minimized
    ):
        wizard = SetupWizard(settings)
        if wizard.exec() != QDialog.DialogCode.Accepted or wizard.result_settings is None:
            return 0
        settings = wizard.result_settings
        if settings.autostart and not set_autostart(True):
            QMessageBox.warning(
                wizard,
                "Startup setting failed",
                "X-Clip could not enable launch-on-login. You can try again from Settings.",
            )
            settings = replace(settings, autostart=False)
        save_settings(settings)

    _controller = XClipController(
        app,
        start_minimized=start_minimized,
        settings=settings,
    )
    return app.exec()
