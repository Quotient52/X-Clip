"""Create a Debian/Ubuntu package from the PyInstaller application directory."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from xclip import __version__


def main() -> None:
    if not shutil.which("dpkg-deb"):
        raise SystemExit("dpkg-deb is required to build the Linux installer.")

    app_dir = ROOT / "dist" / "X-Clip"
    if not (app_dir / "X-Clip").is_file():
        raise SystemExit("Build the PyInstaller application before creating the .deb.")

    with tempfile.TemporaryDirectory(prefix="xclip-deb-") as temp_dir:
        package_root = Path(temp_dir) / "xclip"
        debian_dir = package_root / "DEBIAN"
        install_dir = package_root / "opt" / "xclip"
        bin_dir = package_root / "usr" / "bin"
        applications_dir = package_root / "usr" / "share" / "applications"
        debian_dir.mkdir(parents=True)
        bin_dir.mkdir(parents=True)
        applications_dir.mkdir(parents=True)
        shutil.copytree(app_dir, install_dir)

        (debian_dir / "control").write_text(
            "\n".join(
                (
                    "Package: xclip-instant-replay",
                    f"Version: {__version__}",
                    "Section: video",
                    "Priority: optional",
                    "Architecture: amd64",
                    "Maintainer: Quotient",
                    "Depends: ffmpeg, libc6, libasound2, libegl1, libgl1, libpulse0, libva-drm2, libx11-6, libx11-xcb1, libxext6, libxi6, libxkbcommon0, libxkbcommon-x11-0, libxrender1, libxtst6, libxcb1, libxcb-cursor0, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-randr0, libxcb-render0, libxcb-render-util0, libxcb-shape0, libxcb-shm0, libxcb-sync1, libxcb-xfixes0, libxcb-xinerama0, libxcb-xkb1",
                    "Description: Instant replay screen clipper",
                    " Rolling video buffer and hotkey-based clip saving for X11.",
                    "",
                )
            ),
            encoding="utf-8",
        )
        launcher = bin_dir / "xclip-instant-replay"
        launcher.write_text(
            '#!/bin/sh\nexec /opt/xclip/X-Clip "$@"\n',
            encoding="utf-8",
        )
        launcher.chmod(0o755)
        (applications_dir / "xclip.desktop").write_text(
            "\n".join(
                (
                    "[Desktop Entry]",
                    "Type=Application",
                    "Name=X-Clip",
                    "Comment=Instant replay screen clipper",
                    "Exec=/usr/bin/xclip-instant-replay",
                    "Terminal=false",
                    "Categories=AudioVideo;Video;",
                    "",
                )
            ),
            encoding="utf-8",
        )

        output = ROOT / "dist" / f"xclip-instant-replay_{__version__}_amd64.deb"
        subprocess.run(
            ["dpkg-deb", "--build", "--root-owner-group", str(package_root), str(output)],
            check=True,
        )
        print(f"Created {output}")


if __name__ == "__main__":
    main()
