"""GitHub Releases update checking and verified installer downloads."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from platformdirs import user_cache_dir

from xclip import __version__

GITHUB_REPOSITORY = "Quotient52/X-Clip"
RELEASES_API_URL = (
    f"https://api.github.com/repos/{GITHUB_REPOSITORY}/releases/latest"
)
_USER_AGENT = "X-Clip-Updater"
_CHECKSUM_NAME = "SHA256SUMS.txt"
_MAX_CHECKSUM_BYTES = 1024 * 1024
_MAX_INSTALLER_BYTES = 2 * 1024 * 1024 * 1024


class UpdateError(RuntimeError):
    """Raised when an update cannot be safely checked or downloaded."""


@dataclass(frozen=True)
class UpdateInfo:
    version: str
    tag: str
    release_url: str
    asset_name: str
    asset_url: str
    checksums_url: str


def _version_tuple(version: str) -> tuple[int, int, int]:
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", version)
    if not match:
        raise UpdateError(f"Unsupported release version: {version}")
    return tuple(int(part) for part in match.groups())


def _expected_asset_name(tag: str, system: str, machine: str) -> str:
    system = system.lower()
    machine = machine.lower()
    if machine in {"amd64", "x86_64"}:
        architecture = "x64"
    elif machine in {"arm64", "aarch64"}:
        architecture = "arm64"
    else:
        architecture = machine

    version = tag.removeprefix("v")
    if system in {"win32", "windows"} and architecture == "x64":
        return f"X-Clip-{version}-windows-x64-setup.exe"
    if (
        system in {"darwin", "mac", "macos"}
        and architecture in {"x64", "arm64"}
    ):
        return f"X-Clip-{tag}-macos-{architecture}.dmg"
    if system == "linux" and architecture == "x64":
        return f"xclip-instant-replay_{version}_amd64.deb"
    raise UpdateError(f"Updates are not available for {system}/{machine}.")


def _trusted_release_asset_url(url: str, tag: str, name: str) -> str:
    parsed = urllib.parse.urlparse(url)
    expected_prefix = f"/{GITHUB_REPOSITORY}/releases/download/{tag}/"
    if (
        parsed.scheme != "https"
        or parsed.netloc.lower() != "github.com"
        or not parsed.path.startswith(expected_prefix)
        or parsed.path.rsplit("/", 1)[-1] != name
    ):
        raise UpdateError(f"Release contains an untrusted asset URL for {name}.")
    return url


def _request_bytes(url: str, max_bytes: int) -> bytes:
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": _USER_AGENT,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            data = response.read(max_bytes + 1)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise UpdateError("No published GitHub release was found.") from exc
        raise UpdateError(f"GitHub returned HTTP {exc.code}.") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise UpdateError(f"Could not reach GitHub: {exc}") from exc
    if len(data) > max_bytes:
        raise UpdateError("The GitHub response exceeded the allowed size.")
    return data


def check_for_updates(
    current_version: str = __version__,
    system: str | None = None,
    machine: str | None = None,
) -> UpdateInfo | None:
    """Return a newer platform release, or None when already up to date."""
    try:
        release = json.loads(_request_bytes(RELEASES_API_URL, 2 * 1024 * 1024))
    except json.JSONDecodeError as exc:
        raise UpdateError("GitHub returned invalid release metadata.") from exc
    if not isinstance(release, dict):
        raise UpdateError("GitHub returned invalid release metadata.")

    tag = release.get("tag_name")
    if not isinstance(tag, str):
        raise UpdateError("The latest release does not have a valid tag.")
    latest_version = tag.removeprefix("v")
    if _version_tuple(latest_version) <= _version_tuple(current_version):
        return None

    target_system = system or sys.platform
    target_machine = machine or platform.machine()
    asset_name = _expected_asset_name(tag, target_system, target_machine)
    assets = release.get("assets")
    if not isinstance(assets, list):
        raise UpdateError("The latest release does not contain valid assets.")

    matching = {
        asset.get("name"): asset
        for asset in assets
        if isinstance(asset, dict) and isinstance(asset.get("name"), str)
    }
    installer = matching.get(asset_name)
    checksums = matching.get(_CHECKSUM_NAME)
    if not isinstance(installer, dict) or not isinstance(checksums, dict):
        raise UpdateError(
            f"The latest release is missing {asset_name} or {_CHECKSUM_NAME}."
        )

    installer_url = installer.get("browser_download_url")
    checksum_url = checksums.get("browser_download_url")
    release_url = release.get("html_url")
    if not all(
        isinstance(url, str)
        for url in (installer_url, checksum_url, release_url)
    ):
        raise UpdateError("The latest release contains invalid download URLs.")
    if not release_url.startswith(
        f"https://github.com/{GITHUB_REPOSITORY}/releases/"
    ):
        raise UpdateError(
            "The latest release page is not hosted by the expected repository."
        )

    return UpdateInfo(
        version=latest_version,
        tag=tag,
        release_url=release_url,
        asset_name=asset_name,
        asset_url=_trusted_release_asset_url(installer_url, tag, asset_name),
        checksums_url=_trusted_release_asset_url(checksum_url, tag, _CHECKSUM_NAME),
    )


def _checksum_for_asset(checksum_data: bytes, asset_name: str) -> str:
    try:
        text = checksum_data.decode("ascii")
    except UnicodeDecodeError as exc:
        raise UpdateError("The release checksum file is not valid ASCII.") from exc
    for line in text.splitlines():
        parts = line.split(maxsplit=1)
        if len(parts) != 2:
            continue
        digest, name = parts
        if name.lstrip("*") == asset_name and re.fullmatch(
            r"[0-9a-fA-F]{64}", digest
        ):
            return digest.lower()
    raise UpdateError(f"No valid checksum was published for {asset_name}.")


def download_update(update: UpdateInfo) -> Path:
    """Download an installer and verify it against the release checksum manifest."""
    checksum_data = _request_bytes(update.checksums_url, _MAX_CHECKSUM_BYTES)
    expected_digest = _checksum_for_asset(checksum_data, update.asset_name)
    update_dir = Path(user_cache_dir("X-Clip", "X-Clip")) / "updates"
    try:
        update_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise UpdateError(f"Could not prepare the update directory: {exc}") from exc
    destination = update_dir / update.asset_name
    temporary = destination.with_name(destination.name + ".part")
    request = urllib.request.Request(
        update.asset_url,
        headers={"User-Agent": _USER_AGENT},
    )
    digest = hashlib.sha256()
    total_bytes = 0
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            with temporary.open("wb") as installer:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    if total_bytes > _MAX_INSTALLER_BYTES:
                        raise UpdateError("The installer exceeds the allowed size.")
                    digest.update(chunk)
                    installer.write(chunk)
        if total_bytes == 0:
            raise UpdateError("The downloaded installer is empty.")
        if digest.hexdigest() != expected_digest:
            raise UpdateError("The installer checksum does not match the release.")
        os.replace(temporary, destination)
    except UpdateError:
        temporary.unlink(missing_ok=True)
        raise
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        temporary.unlink(missing_ok=True)
        raise UpdateError(f"Could not download the update: {exc}") from exc
    return destination


def launch_update_installer(path: Path, system: str | None = None) -> None:
    """Open the downloaded installer using the platform's normal installer flow."""
    target_system = system or sys.platform
    if target_system == "win32":
        command = [str(path)]
    elif target_system == "darwin":
        command = ["open", str(path)]
    elif target_system == "linux":
        command = ["xdg-open", str(path)]
    else:
        raise UpdateError(f"Updates are not available for {target_system}.")
    try:
        subprocess.Popen(command)
    except OSError as exc:
        raise UpdateError(f"Could not open the installer: {exc}") from exc
