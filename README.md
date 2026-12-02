# X-Clip

**X-Clip** is an open-source instant-replay screen clipper for Windows, macOS, and Linux/X11. It keeps a rolling FFmpeg segment buffer and saves recent gameplay with a global hotkey.

## Features

- **Low-Overhead Rolling Buffer:** Uses hardware-accelerated H.264 encoders (`h264_nvenc`, `h264_amf`, `h264_qsv` on Windows; `h264_videotoolbox` on macOS; `libx264` fallback) writing short rolling segments instead of storing uncompressed frames in RAM.
- **Platform Capture:** Uses FFmpeg DXGI Desktop Duplication (`ddagrab`) on Windows (with `gdigrab` fallback), `avfoundation` on macOS, and `x11grab` on Linux/X11.
- **Instant Zero-Reencode Save:** Global hotkey (`Alt+F10` by default) remuxes the buffered window via `-c copy` in a fraction of a second.
- **Non-Intrusive OSD:** Click-through, non-focus-stealing overlay notification (`Clip Saved!`) that will not alt-tab or stutter fullscreen games.
- **Modern Dashboard & System Tray:** Grid view with thumbnails, built-in video preview player, rename/delete controls, hotkey recorder, capture settings, output directory picker, and launch-on-login support.

## Prerequisites

- **Python 3.10+**
- **FFmpeg and FFprobe** available on `PATH` (FFmpeg 6.0+ recommended for Windows `ddagrab`; macOS: `brew install ffmpeg`; Debian/Ubuntu: `sudo apt install ffmpeg`).
- **macOS Permissions:** Grant **Screen Recording** and **Accessibility** (or **Input Monitoring**) permissions to your terminal/Python or packaged app in *System Settings → Privacy & Security*.
- **Linux:** X11 is required for screen capture and global hotkeys. Wayland capture is not supported. Linux audio loopback discovery is not implemented.

## Platform support and known limitations

| Platform | Capture | Global hotkey | Installer |
| --- | --- | --- | --- |
| Windows x64 | DXGI Desktop Duplication, or GDI fallback | Yes | Inno Setup `.exe` |
| macOS (runner architecture) | AVFoundation | Yes, subject to privacy permissions | `.dmg` |
| Debian/Ubuntu x64 on X11 | X11 screen capture | X11 only | `.deb` |

Installers do not bundle FFmpeg. Install FFmpeg separately and ensure it is available on `PATH` (macOS Homebrew locations are also checked). Installers are currently unsigned; macOS may require manually allowing the app in Privacy & Security. Linux is X11-only; Wayland desktops are not supported. System audio capture depends on a discoverable loopback device and is not supported on Linux.

## Setup & Running

On first normal launch, X-Clip opens a setup screen to check FFmpeg/FFprobe, choose the
replay hotkey and duration, set the clips folder, and configure launch-on-login.
The default hotkey is **Alt+F10** and the default replay is the **last 30 seconds**.
You can reopen the setup and diagnostics from **Settings → Setup & Diagnostics**.
X-Clip cannot guarantee a shortcut is unused by other applications; a modifier
combination is recommended. The hotkey only works while the replay buffer is active.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS:
source .venv/bin/activate

pip install -r requirements.txt
pip install -e .
```

Launch X-Clip:

```bash
python -m xclip
# Or start silently in the system tray:
python -m xclip --minimized
```

## Installers and GitHub releases

Pushing a version tag matching `pyproject.toml` (for example `v0.1.0`) runs the release workflow and attaches platform installers to a GitHub Release:

```bash
git tag v0.1.0
git push origin v0.1.0
```

The workflow builds the Windows installer, a macOS disk image for the hosted runner architecture, and a Debian/Ubuntu x64 package. Linux packages can be installed with `sudo apt install ./xclip-instant-replay_<version>_amd64.deb`; apt installs FFmpeg as a package dependency. The project must be pushed to a GitHub repository with Actions enabled before these release assets can be generated.

X-Clip checks for a newer GitHub Release when it starts. It asks before downloading
and opening the platform installer; installers are checked against the release's
`SHA256SUMS.txt` first. You can also check manually from **Settings → Check for
Updates**. The Windows installer, macOS disk image, or Linux package manager may
require an additional confirmation to finish installation.

To build locally, install the `build` extra (`python -m pip install -e ".[build]"`) and run `python packaging/build.py`. The platform-specific installer steps are in `.github/workflows/release.yml`.

## Running Tests

```bash
pytest
```

The MIT license is in [LICENSE](LICENSE). Third-party notices and available dependency license texts are included in the installed application. FFmpeg is a separate runtime dependency and is not redistributed by these installers.
