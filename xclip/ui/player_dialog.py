"""Lightweight inline video player dialog for previewing saved clips."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QCloseEvent
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)


def _format_ms(ms: int) -> str:
    total_sec = max(0, ms // 1000)
    minutes, seconds = divmod(total_sec, 60)
    return f"{minutes:02d}:{seconds:02d}"


class ClipPlayerDialog(QDialog):
    """Modal preview player powered by QtMultimedia."""

    def __init__(self, clip_path: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._clip_path = clip_path
        self.setWindowTitle(clip_path.name)
        self.resize(860, 540)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        self._video = QVideoWidget(self)
        layout.addWidget(self._video, 1)

        controls = QHBoxLayout()
        self._play_btn = QPushButton("Pause", self)
        self._play_btn.setObjectName("PrimaryButton")
        controls.addWidget(self._play_btn)

        self._slider = QSlider(Qt.Orientation.Horizontal, self)
        controls.addWidget(self._slider, 1)

        self._time_label = QLabel("00:00 / 00:00", self)
        self._time_label.setObjectName("StatusHint")
        controls.addWidget(self._time_label)
        layout.addLayout(controls)

        self._audio = QAudioOutput(self)
        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._audio)
        self._player.setVideoOutput(self._video)

        self._play_btn.clicked.connect(self._toggle_play)
        self._slider.sliderMoved.connect(self._player.setPosition)
        self._player.positionChanged.connect(self._on_position_changed)
        self._player.durationChanged.connect(self._on_duration_changed)
        self._player.playbackStateChanged.connect(self._on_state_changed)

        self._player.setSource(QUrl.fromLocalFile(str(clip_path)))
        self._player.play()

    def _toggle_play(self) -> None:
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._player.pause()
        else:
            self._player.play()

    def _on_state_changed(self, state: QMediaPlayer.PlaybackState) -> None:
        self._play_btn.setText(
            "Pause" if state == QMediaPlayer.PlaybackState.PlayingState else "Play"
        )

    def _on_duration_changed(self, duration: int) -> None:
        self._slider.setRange(0, duration)
        self._update_time_label(self._player.position(), duration)

    def _on_position_changed(self, position: int) -> None:
        if not self._slider.isSliderDown():
            self._slider.setValue(position)
        self._update_time_label(position, self._player.duration())

    def _update_time_label(self, pos: int, dur: int) -> None:
        self._time_label.setText(f"{_format_ms(pos)} / {_format_ms(dur)}")

    def closeEvent(self, event: QCloseEvent) -> None:
        self._player.stop()
        super().closeEvent(event)
