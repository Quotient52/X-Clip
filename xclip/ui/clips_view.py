"""Clip library grid view for watching, renaming, and managing replays."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from xclip.capture.clip_saver import get_thumbnail_path
from xclip.ui.player_dialog import ClipPlayerDialog


class _ClipCard(QFrame):
    """Card displaying a single saved clip thumbnail, metadata, and actions."""

    def __init__(
        self,
        clip_path: Path,
        on_play,
        on_rename,
        on_delete,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("ClipCard")
        self._clip_path = clip_path

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        thumb_label = QLabel(self)
        thumb_label.setFixedHeight(140)
        thumb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        thumb_label.setStyleSheet(
            "background-color: #0E1117; border-radius: 8px; color: #6B7280;"
        )
        thumb_path = get_thumbnail_path(clip_path)
        if thumb_path.is_file():
            pix = QPixmap(str(thumb_path))
            if not pix.isNull():
                thumb_label.setPixmap(
                    pix.scaled(
                        260,
                        140,
                        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
        else:
            thumb_label.setText("MP4 Replay")
        layout.addWidget(thumb_label)

        title = QLabel(clip_path.stem, self)
        title.setStyleSheet("font-weight: 600; background: transparent;")
        title.setWordWrap(False)
        layout.addWidget(title)

        stat = clip_path.stat()
        size_mb = stat.st_size / (1024 * 1024)
        modified = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
        meta = QLabel(f"{modified}  •  {size_mb:.1f} MB", self)
        meta.setObjectName("StatusHint")
        layout.addWidget(meta)

        actions = QHBoxLayout()
        play_btn = QPushButton("Watch", self)
        play_btn.setObjectName("PrimaryButton")
        play_btn.clicked.connect(lambda: on_play(clip_path))

        rename_btn = QPushButton("Rename", self)
        rename_btn.setObjectName("SecondaryButton")
        rename_btn.clicked.connect(lambda: on_rename(clip_path))

        del_btn = QPushButton("Delete", self)
        del_btn.setObjectName("DangerButton")
        del_btn.clicked.connect(lambda: on_delete(clip_path))

        actions.addWidget(play_btn, 1)
        actions.addWidget(rename_btn)
        actions.addWidget(del_btn)
        layout.addLayout(actions)


class ClipsView(QWidget):
    """Scrollable grid of saved replay clips with search and folder access."""

    def __init__(self, clips_dir: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._clips_dir = Path(clips_dir)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 24)
        outer.setSpacing(16)

        top_bar = QHBoxLayout()
        title = QLabel("Saved Clips", self)
        title.setObjectName("ViewTitle")
        top_bar.addWidget(title)
        top_bar.addStretch(1)

        self._search_edit = QLineEdit(self)
        self._search_edit.setPlaceholderText("Filter clips...")
        self._search_edit.setFixedWidth(220)
        self._search_edit.textChanged.connect(self.refresh)
        top_bar.addWidget(self._search_edit)

        open_dir_btn = QPushButton("Open Folder", self)
        open_dir_btn.setObjectName("SecondaryButton")
        open_dir_btn.clicked.connect(self._open_clips_folder)
        top_bar.addWidget(open_dir_btn)

        refresh_btn = QPushButton("Refresh", self)
        refresh_btn.setObjectName("SecondaryButton")
        refresh_btn.clicked.connect(self.refresh)
        top_bar.addWidget(refresh_btn)

        outer.addLayout(top_bar)

        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._grid_host = QWidget(self._scroll)
        self._grid = QGridLayout(self._grid_host)
        self._grid.setContentsMargins(0, 0, 8, 0)
        self._grid.setSpacing(16)
        self._scroll.setWidget(self._grid_host)
        outer.addWidget(self._scroll, 1)

    def set_clips_directory(self, clips_dir: Path) -> None:
        self._clips_dir = Path(clips_dir)
        self.refresh()

    def refresh(self) -> None:
        """Reload clip cards from disk matching the active search filter."""
        while self._grid.count():
            item = self._grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        self._clips_dir.mkdir(parents=True, exist_ok=True)
        query = self._search_edit.text().strip().lower()
        clips = sorted(
            (
                p
                for p in self._clips_dir.iterdir()
                if p.is_file() and p.suffix.lower() in {".mp4", ".mkv"}
            ),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if query:
            clips = [c for c in clips if query in c.stem.lower()]

        if not clips:
            empty = QLabel(
                "No clips saved yet. Press your hotkey while playing or click 'Save Clip Now'.",
                self._grid_host,
            )
            empty.setObjectName("EmptyHint")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._grid.addWidget(empty, 0, 0)
            return

        columns = 3
        for idx, clip_path in enumerate(clips):
            card = _ClipCard(
                clip_path,
                on_play=self._play_clip,
                on_rename=self._rename_clip,
                on_delete=self._delete_clip,
                parent=self._grid_host,
            )
            self._grid.addWidget(card, idx // columns, idx % columns)

        self._grid.setRowStretch((len(clips) // columns) + 1, 1)

    def _play_clip(self, clip_path: Path) -> None:
        dialog = ClipPlayerDialog(clip_path, self)
        dialog.exec()

    def _rename_clip(self, clip_path: Path) -> None:
        new_stem, ok = QInputDialog.getText(
            self, "Rename Clip", "Clip name:", text=clip_path.stem
        )
        if not ok or not new_stem.strip():
            return
        target = clip_path.with_name(f"{new_stem.strip()}{clip_path.suffix}")
        if target.exists():
            QMessageBox.warning(self, "Rename Failed", "A clip with that name already exists.")
            return

        old_thumb = get_thumbnail_path(clip_path)
        clip_path.rename(target)
        if old_thumb.is_file():
            old_thumb.rename(get_thumbnail_path(target))
        self.refresh()

    def _delete_clip(self, clip_path: Path) -> None:
        confirm = QMessageBox.question(
            self,
            "Delete Clip",
            f"Permanently delete '{clip_path.name}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return

        thumb = get_thumbnail_path(clip_path)
        clip_path.unlink(missing_ok=True)
        thumb.unlink(missing_ok=True)
        self.refresh()

    def _open_clips_folder(self) -> None:
        self._clips_dir.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._clips_dir)))
