"""Build the frozen X-Clip application directory for the current host OS."""

from __future__ import annotations

import os
import shutil
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import PyInstaller.__main__

logo_path = ROOT / "X-Clip.ico"
if not logo_path.is_file():
    raise FileNotFoundError(f"Application logo not found: {logo_path}")

pyinstaller_args = [
    str(ROOT / "xclip" / "__main__.py"),
    "--noconfirm",
    "--clean",
    "--windowed",
    "--onedir",
    "--name",
    "X-Clip",
    "--distpath",
    str(ROOT / "dist"),
    "--workpath",
    str(ROOT / "build" / "pyinstaller"),
    "--specpath",
    str(ROOT / "build" / "spec"),
    "--paths",
    str(ROOT),
    "--collect-submodules",
    "pynput",
    "--add-data",
    f"{logo_path}{os.pathsep}.",
]
if sys.platform == "win32":
    pyinstaller_args.extend(["--icon", str(logo_path)])

PyInstaller.__main__.run(pyinstaller_args)

bundle_dir = (
    ROOT / "dist" / "X-Clip.app" / "Contents" / "Resources"
    if sys.platform == "darwin"
    else ROOT / "dist" / "X-Clip"
)
license_dir = bundle_dir / "THIRD_PARTY_LICENSES"
license_dir.mkdir(parents=True, exist_ok=True)
shutil.copy2(ROOT / "LICENSE", license_dir / "X-Clip-MIT-LICENSE")
shutil.copy2(
    ROOT / "THIRD_PARTY_NOTICES.md",
    license_dir / "THIRD_PARTY_NOTICES.md",
)

for distribution_name in (
    "PySide6",
    "PySide6_Essentials",
    "PySide6_Addons",
    "shiboken6",
    "PyInstaller",
    "pynput",
    "platformdirs",
    "ffmpeg-python",
    "future",
    "six",
):
    package = metadata.distribution(distribution_name)
    for package_file in package.files or ():
        relative = str(package_file)
        if ".dist-info/licenses/" not in relative:
            continue
        source = package.locate_file(package_file)
        if source.is_file():
            destination = license_dir / distribution_name / Path(relative).name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
