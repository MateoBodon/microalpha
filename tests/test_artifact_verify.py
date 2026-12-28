from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from microalpha.artifact_verify import verify_artifact_dir
from microalpha.audit_lab import run_audit_lab
from microalpha.market_case import run_market_case


def test_public_verifier_accepts_audit_and_market_receipts(tmp_path: Path):
    audit = tmp_path / "audit"
    market = tmp_path / "market"
    run_audit_lab(audit)
    run_market_case(market)

    assert verify_artifact_dir(audit)["status"] == "pass"
    assert verify_artifact_dir(market)["status"] == "pass"


def test_public_verifier_rejects_tampering(tmp_path: Path):
    audit = tmp_path / "audit"
    run_audit_lab(audit)
    (audit / "comparison.csv").write_text("tampered\n", encoding="utf-8")

    with pytest.raises(ValueError, match="hash mismatch"):
        verify_artifact_dir(audit)


@pytest.mark.parametrize("include_source", [False, True])
def test_documented_chart_command_checks_sessions_and_windows(include_source):
    command = [
        sys.executable,
        "-m",
        "microalpha",
        "verify",
        "docs/assets/market_case",
        "--require-market",
    ]
    if include_source:
        command.extend(["--input", "data/factors/ff5_mom_daily.csv"])
    checked = subprocess.run(command, check=True, capture_output=True, text=True)
    report = json.loads(checked.stdout)
    render = [sys.executable, "scripts/plot_market_replay.py"]
    chart = subprocess.run(
        render, input=checked.stdout, text=True, capture_output=True, check=True
    )
    assert chart.stdout == Path("docs/assets/replay_intervals.svg").read_text(
        encoding="utf-8"
    )
    for key in ["observations", "independent_decision_windows"]:
        changed = json.loads(checked.stdout)
        changed["replay"][key] = report["replay"][key] - 1
        failed = subprocess.run(
            render, input=json.dumps(changed), text=True, capture_output=True
        )
        assert failed.returncode != 0 and "Review the sample dates" in failed.stderr
