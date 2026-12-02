"""CLI entry point for `python -m xclip`."""

from __future__ import annotations

import argparse
import sys

from xclip.app import run_app


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="xclip", description="X-Clip Instant Replay")
    parser.add_argument(
        "--minimized",
        action="store_true",
        help="Start silently in the system tray.",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable verbose debug logging.",
    )
    args = parser.parse_args(argv)
    return run_app(start_minimized=args.minimized, debug=args.debug)


if __name__ == "__main__":
    sys.exit(main())
