# SPDX-License-Identifier: GPL-3.0-or-later
"""Entry point for `python -m openn3display` and the packaged Windows executable."""

from __future__ import annotations

import sys


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] in {
        "stream",
        "headtrack",
        "status",
        "probe-gpu",
        "enable-adb",
        "install-persist",
        "uninstall-persist",
        "persist-status",
        "restore",
        "verify-backups",
        "backup-vendor",
        "analog-status",
        "analog-update",
        "analog-install",
        "analog-uninstall",
        "analog-install-menu",
        "analog-remove-menu",
        "analog-uninstall-all",
        "analog-start",
        "analog-stop",
        "analog-tune",
        "analog-scan",
        "analog-synth",
        "analog-dvr",
        "--help",
        "-h",
        "--version",
    }:
        from openn3display.cli import main as cli_main

        return cli_main(sys.argv[1:])

    from openn3display.app import launch_gui

    return launch_gui()


if __name__ == "__main__":
    raise SystemExit(main())
