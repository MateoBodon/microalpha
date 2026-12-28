from __future__ import annotations

import json
from pathlib import Path

import pytest

from microalpha.runner import run_from_config


def test_runner_executes_flagship_strategy(tmp_path: Path) -> None:
    artifact_dir = tmp_path / "artifacts"
    result = run_from_config(
        "configs/flagship_sample.yaml",
        override_artifacts_dir=str(artifact_dir),
    )

    metrics_info = result["metrics"]
    metrics_path = Path(metrics_info["metrics_path"])
    assert metrics_path.exists()
    metrics = json.loads(metrics_path.read_text())
    assert "sharpe_ratio" in metrics
    assert "sharpe_ratio_se" in metrics

    bootstrap_path = Path(result["bootstrap_path"])
    assert bootstrap_path.exists()
    bootstrap_samples = json.loads(bootstrap_path.read_text())
    assert isinstance(bootstrap_samples, list)
    assert len(bootstrap_samples) >= 1024
    assert all(isinstance(x, (int, float)) for x in bootstrap_samples)
    assert metrics_info.get("bootstrap_samples", 0) >= 1024
    assert 0.0 <= float(metrics_info.get("bootstrap_p_value", 0.5)) <= 1.0

    exposures_path = Path(result["exposures_path"])
    assert exposures_path.exists()
    exposures = exposures_path.read_text().strip().splitlines()
    assert exposures and exposures[0].startswith("symbol")

    replay_single_account(metrics_path.parent, metrics)


def replay_single_account(folder: Path, metrics: dict) -> None:
    from collections import defaultdict
    from datetime import date
    from decimal import Decimal as D

    from scripts.audit_sample_folds import (
        FILES,
        Account,
        check,
        decode,
        stamp,
        table,
        weekdays,
    )

    prices = {p.stem: {r["date"]: D(r["close"]) for r in table(p)} for p in FILES[2:]}
    meta = {row["symbol"]: row for row in table(FILES[0])}
    by_date = defaultdict(list)
    for line in (folder / "trades.jsonl").read_text().splitlines():
        fill = decode(line)
        by_date[fill["timestamp"]].append(fill)
    assert len(by_date) == 15 and sum(map(len, by_date.values())) == 32
    last = max(by_date)
    assert last == stamp(date(2020, 7, 2))
    a = Account()
    marks = table(folder / "equity_curve.csv")
    start, end = date(2020, 1, 2), date(2021, 11, 24)
    expected = weekdays(start, 1 + (end - start).days)
    peak = previous = a.cash
    decline = shorts = D(0)
    assert len(marks) == 495 and sum(stamp(d) > last for d in expected) == 364
    for day, row in zip(expected, marks, strict=True):
        ts = stamp(day)
        assert int(row["timestamp"]) == ts
        mid = {s: series[day.isoformat()] for s, series in prices.items()}
        a.carry(mid, meta)
        for fill in by_date.pop(ts, []):
            symbol = fill["symbol"]
            before = max(0, -a.positions[symbol])
            a.fill(fill, mid, meta, "ioc")
            shorts += max(0, -a.positions[symbol] - before) * mid[symbol]
        balance, net, gross = a.mark(mid)
        check(row, "equity", balance, D("1e-6"))
        check(row, "returns", balance / previous - 1)
        check(row, "exposure", net)
        check(row, "gross_exposure", gross)
        peak = max(peak, balance)
        if 1 - balance / peak > decline:
            decline = 1 - balance / peak
            trough = ts
        previous = balance
    controls = decode((folder / "daily_controls.json").read_text())
    assert controls["members"] == 6
    entry = "2020-02-04"
    for iso, day, level in zip(
        controls["dates"], expected, controls["basket"], strict=True
    ):
        assert iso == day.isoformat()
        value = D(1000000)
        if iso > entry:
            value *= sum(seq[iso] / seq[entry] for seq in prices.values()) / D(6)
        assert abs(value - D(level)) < D("1e-6")
    assert not by_date and trough > last
    assert abs(shorts - D("401499.953465")) < D("1e-6")
    recorded = decode((folder / "metrics.json").read_text())
    for field, amount in (
        ("total_turnover", a.turnover),
        ("commission_total", a.commission),
        ("borrow_cost_total", a.borrow),
        ("max_drawdown", decline),
    ):
        check(recorded, field, amount, D("1e-6"))
    assert metrics["bootstrap_nonpositive_share"] == metrics["bootstrap_p_value"]


def test_first_report_includes_actual_costs_and_keeps_archived_summary(
    tmp_path, monkeypatch
):
    import sys

    from microalpha import cli

    run = run_from_config(
        "configs/flagship_sample.yaml", override_artifacts_dir=str(tmp_path / "runs")
    )
    folder = Path(run["artifacts_dir"])
    monkeypatch.chdir(tmp_path)
    old = tmp_path / "reports/summaries/flagship_mom.md"
    old.parent.mkdir(parents=True)
    old.write_text("historical")
    monkeypatch.setattr(
        sys, "argv", ["microalpha", "report", "--artifact-dir", str(folder)]
    )
    cli.main()
    page = (folder / "summary.md").read_text(encoding="utf-8")
    assert old.read_text() == "historical" and "Synthetic example" in page
    assert "364 observations" in page and "Reality Check" not in page
    assert "p-value" not in page and "at or below zero" in page
    assert "$16,086.46" in page and "$12.18" in page
    assert "+$4,710.38" in page and "−$11,376.08" in page and "−$27,462.54" in page
    assert "Cost sensitivity" in page and "Robustness artifacts unavailable" not in page
    coverage = json.loads((folder / "metadata_coverage.json").read_text())
    assert coverage["meta_source"] == "fixed input checked at run time"
    assert all(x == 1 for x in coverage["coverage"].values())
    manifest = json.loads((folder / "manifest.json").read_text())
    assert len(manifest["config_summary"]["panel_sha256"]) == 64
    assert abs(coverage["totals"]["short_notional"] - 401499.953465) < 1e-6
    assert not (folder / "baselines.csv").exists()
    assert all(
        (folder / image).read_bytes().startswith(b"\x89PNG")
        for image in ("equity_curve.png", "bootstrap_hist.png")
    )

    assert "Same dates, three ways to hold the money" in page
    assert "Idle cash" in page and "Equal dollars" in page
    assert "daily_controls.json" in page

    assert "960,075.84" in page and "988,623.92" in page
    assert "31 Jan 2020" in page and "04 Feb 2020" in page
    compare = folder / "daily_controls.json"
    raw = compare.read_bytes()
    before = {
        p: p.read_bytes() for p in folder.iterdir() if p.is_file() and p != compare
    }
    compare.write_bytes(raw.replace(b"2020-02-04", b"2020-02-05"))
    with pytest.raises(SystemExit) as bad:
        cli.main()
    assert bad.value.code == 2
    assert all(p.read_bytes() == saved for p, saved in before.items())
    compare.write_bytes(raw)
    from microalpha.reporting.summary import generate_summary

    cost_file = folder / "cost_sensitivity.json"
    saved_costs = cost_file.read_bytes()
    inflated = json.loads(saved_costs)
    inflated["grid"][1]["sharpe_ratio"] = 12123.0
    cost_file.write_text(json.dumps(inflated))
    with pytest.raises(ValueError, match="Cost table"):
        generate_summary(folder)
    cost_file.write_bytes(saved_costs)
    compare.unlink()
    with pytest.raises(SystemExit) as missing:
        cli.main()
    assert missing.value.code == 2
    assert all(p.read_bytes() == saved for p, saved in before.items())


def test_passive_index_buys_once_from_a_strictly_older_list(tmp_path):
    import pandas as pd

    from microalpha.reporting.daily_controls import save_controls

    days = pd.date_range("2020-04-03", periods=6, freq="B")
    prices = {
        s: pd.DataFrame({"close": values}, index=days)
        for s, values in {
            "A": [7, 70, 3, 10, 20, 10],
            "B": [8, 80, 4, 20, 10, 40],
            "C": [9, 90, 5, 90, 900, 9],
        }.items()
    }

    def save(mapping):
        digest = save_controls(tmp_path, prices, mapping, 100.0, "panel")
        record = json.loads((tmp_path / "daily_controls.json").read_text())
        return digest, record

    available = {days[1]: pd.DataFrame(index=["B", "A"])}
    digest, reference = save(available)
    assert reference["decision"] == days[2].date().isoformat()
    assert reference["entry"] == days[3].date().isoformat()
    assert reference["basket"] == [100, 100, 100, 100, 125, 150]
    assert reference["cash"] == [100] * 6
    assert save({**available, days[2]: pd.DataFrame(index=["C"])})[0] == digest
    # A later correction to a price must change only its own buy-and-hold mark.
    prices["A"].loc[days[-1], "close"] = 12
    assert save(available)[1]["basket"] == [100, 100, 100, 100, 125, 160]
    with pytest.raises(ValueError, match="prior snapshot"):
        save({days[4]: pd.DataFrame(index=["A"])})
    with pytest.raises(ValueError, match="declared panel"):
        save({days[1]: pd.DataFrame(index=["X"])})
    prices["A"] = prices["A"].iloc[1:]
    with pytest.raises(ValueError, match="every close"):
        save(available)
