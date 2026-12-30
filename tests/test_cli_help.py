from __future__ import annotations

import subprocess
import sys


def test_cli_help_displays_commands() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "microalpha.cli", "--help"],
        capture_output=True,
        text=True,
        check=True,
    )

    stdout = result.stdout.lower()
    assert "usage:" in stdout
    for command in ("run", "wfv", "report", "info"):
        assert command in stdout


def test_verifier_help_skips_font_discovery() -> None:
    # A fresh process catches plotting imports hidden by a warm test session.
    result = subprocess.run(
        [sys.executable, "-X", "importtime", "-m", "microalpha", "verify", "--help"],
        capture_output=True,
        text=True,
        check=True,
    )

    assert "--require-market" in result.stdout
    assert "matplotlib.font_manager" not in result.stderr
    assert "matplotlib.pyplot" not in result.stderr
