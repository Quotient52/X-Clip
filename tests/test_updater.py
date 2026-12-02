"""Tests for GitHub release selection and installer verification."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from xclip.config.settings import AppSettings
from xclip.ui.settings_view import SettingsView
from xclip.utils.updater import (
    GITHUB_REPOSITORY,
    UpdateError,
    UpdateInfo,
    check_for_updates,
    download_update,
)


def _release_payload(tag: str = "v0.2.0") -> bytes:
    version = tag.removeprefix("v")
    base_url = (
        f"https://github.com/{GITHUB_REPOSITORY}/releases/download/{tag}"
    )
    asset_names = (
        f"X-Clip-{version}-windows-x64-setup.exe",
        f"X-Clip-{tag}-macos-arm64.dmg",
        f"xclip-instant-replay_{version}_amd64.deb",
        "SHA256SUMS.txt",
    )
    return json.dumps(
        {
            "tag_name": tag,
            "html_url": f"https://github.com/{GITHUB_REPOSITORY}/releases/tag/{tag}",
            "assets": [
                {
                    "name": name,
                    "browser_download_url": f"{base_url}/{name}",
                }
                for name in asset_names
            ],
        }
    ).encode()


def test_check_for_updates_selects_platform_asset(monkeypatch) -> None:
    monkeypatch.setattr(
        "xclip.utils.updater.urllib.request.urlopen",
        lambda *args, **kwargs: io.BytesIO(_release_payload()),
    )

    update = check_for_updates("0.1.0", "win32", "AMD64")

    assert update is not None
    assert update.version == "0.2.0"
    assert update.asset_name == "X-Clip-0.2.0-windows-x64-setup.exe"


@pytest.mark.parametrize(
    ("system", "machine", "asset_name"),
    (
        ("darwin", "arm64", "X-Clip-v0.2.0-macos-arm64.dmg"),
        ("linux", "x86_64", "xclip-instant-replay_0.2.0_amd64.deb"),
    ),
)
def test_check_for_updates_selects_macos_and_linux_assets(
    monkeypatch, system: str, machine: str, asset_name: str
) -> None:
    monkeypatch.setattr(
        "xclip.utils.updater.urllib.request.urlopen",
        lambda *args, **kwargs: io.BytesIO(_release_payload()),
    )

    update = check_for_updates("0.1.0", system, machine)

    assert update is not None
    assert update.asset_name == asset_name


def test_check_for_updates_rejects_untrusted_download_host(monkeypatch) -> None:
    payload = json.loads(_release_payload())
    payload["assets"][0]["browser_download_url"] = (
        "https://example.com/X-Clip-0.2.0-windows-x64-setup.exe"
    )
    monkeypatch.setattr(
        "xclip.utils.updater.urllib.request.urlopen",
        lambda *args, **kwargs: io.BytesIO(json.dumps(payload).encode()),
    )

    with pytest.raises(UpdateError, match="untrusted"):
        check_for_updates("0.1.0", "win32", "AMD64")


def test_check_for_updates_returns_none_when_current(monkeypatch) -> None:
    monkeypatch.setattr(
        "xclip.utils.updater.urllib.request.urlopen",
        lambda *args, **kwargs: io.BytesIO(_release_payload("v0.1.0")),
    )

    assert check_for_updates("0.1.0", "win32", "AMD64") is None


def test_download_update_verifies_checksum_and_saves_installer(
    monkeypatch, tmp_path: Path
) -> None:
    installer_data = b"installer contents"
    checksum_line = (
        f"{hashlib.sha256(installer_data).hexdigest()}  "
        "X-Clip-0.2.0-windows-x64-setup.exe\n"
    )
    checksum_data = checksum_line.encode()
    responses = iter((io.BytesIO(checksum_data), io.BytesIO(installer_data)))
    monkeypatch.setattr(
        "xclip.utils.updater.urllib.request.urlopen",
        lambda *args, **kwargs: next(responses),
    )
    monkeypatch.setattr(
        "xclip.utils.updater.user_cache_dir",
        lambda *args, **kwargs: str(tmp_path),
    )
    update = UpdateInfo(
        version="0.2.0",
        tag="v0.2.0",
        release_url="https://github.com/Quotient52/X-Clip/releases/tag/v0.2.0",
        asset_name="X-Clip-0.2.0-windows-x64-setup.exe",
        asset_url="https://github.com/Quotient52/X-Clip/releases/download/v0.2.0/"
        "X-Clip-0.2.0-windows-x64-setup.exe",
        checksums_url="https://github.com/Quotient52/X-Clip/releases/download/v0.2.0/"
        "SHA256SUMS.txt",
    )

    downloaded = download_update(update)

    assert downloaded.read_bytes() == installer_data


def test_download_update_rejects_checksum_mismatch(
    monkeypatch, tmp_path: Path
) -> None:
    responses = iter(
        (
            io.BytesIO(f"{'0' * 64}  update.exe\n".encode()),
            io.BytesIO(b"unverified installer"),
        )
    )
    monkeypatch.setattr(
        "xclip.utils.updater.urllib.request.urlopen",
        lambda *args, **kwargs: next(responses),
    )
    monkeypatch.setattr(
        "xclip.utils.updater.user_cache_dir",
        lambda *args, **kwargs: str(tmp_path),
    )
    update = UpdateInfo(
        version="0.2.0",
        tag="v0.2.0",
        release_url="https://github.com/Quotient52/X-Clip/releases/tag/v0.2.0",
        asset_name="update.exe",
        asset_url=(
            "https://github.com/Quotient52/X-Clip/releases/download/v0.2.0/"
            "update.exe"
        ),
        checksums_url="https://github.com/Quotient52/X-Clip/releases/download/v0.2.0/"
        "SHA256SUMS.txt",
    )

    with pytest.raises(UpdateError, match="checksum"):
        download_update(update)

    assert not (tmp_path / "updates" / "update.exe.part").exists()


def test_settings_view_emits_update_check_and_disables_button_while_busy(
    monkeypatch,
) -> None:
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    view = SettingsView(AppSettings())
    emitted: list[bool] = []
    view.check_updates_requested.connect(lambda: emitted.append(True))

    view._check_updates_btn.click()
    view.set_update_status("Checking for updates...", busy=True)

    assert emitted == [True]
    assert not view._check_updates_btn.isEnabled()

    view.set_update_status("X-Clip is up to date.")
    assert view._check_updates_btn.isEnabled()
    view.close()
    app.quit()
