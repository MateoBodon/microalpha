from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest
import yaml

from microalpha.reporting.robustness import (
    compute_cost_sensitivity,
    compute_metadata_coverage,
    write_robustness_artifacts,
)
from microalpha.reporting.summary import generate_summary


def _write_equity(tmp_path: Path) -> Path:
    dates = pd.date_range("2025-01-01", periods=5, freq="D")
    equity = pd.Series(
        [1_000_000, 1_010_000, 1_005_000, 1_020_000, 1_025_000], index=dates
    )
    df = pd.DataFrame(
        {
            "timestamp": [d.value for d in dates],
            "equity": equity,
            "exposure": 0.5,
            "returns": equity.pct_change().fillna(0.0),
        }
    )
    path = tmp_path / "equity_curve.csv"
    df.to_csv(path, index=False)
    return path


def _write_flat_equity(tmp_path: Path) -> Path:
    dates = pd.date_range("2025-01-01", periods=5, freq="D")
    equity = pd.Series([1_000_000] * len(dates), index=dates)
    df = pd.DataFrame(
        {
            "timestamp": [d.value for d in dates],
            "equity": equity,
            "exposure": 0.0,
            "returns": equity.pct_change().fillna(0.0),
        }
    )
    path = tmp_path / "equity_curve.csv"
    df.to_csv(path, index=False)
    return path


def test_cost_sensitivity_generates_grid(tmp_path: Path) -> None:
    artifact_dir = tmp_path / "artifacts"
    artifact_dir.mkdir()
    _write_equity(artifact_dir)

    trades = [
        {
            "timestamp": pd.Timestamp("2025-01-02").value,
            "symbol": "AAA",
            "qty": 100,
            "price": 10.0,
            "commission": 5.0,
            "slippage": 0.02,
        },
        {
            "timestamp": pd.Timestamp("2025-01-03").value,
            "symbol": "AAA",
            "qty": -50,
            "price": 11.0,
            "commission": 2.5,
            "slippage": 0.01,
        },
    ]
    trades_path = artifact_dir / "trades.jsonl"
    trades_path.write_text("\n".join(json.dumps(t) for t in trades), encoding="utf-8")

    result = compute_cost_sensitivity(artifact_dir, multipliers=(0.5, 1.0, 2.0))
    assert result["method"] == "ex_post_cost_scaling"
    grid = {row["multiplier"]: row for row in result["grid"]}
    assert grid[2.0]["final_equity"] == 1025000 - (5 + 2 + 2.5 + 0.5)
    assert grid[0.5]["final_equity"] == 1025000 + 5
    assert 1.0 in grid
    assert abs(grid[1.0]["cost_drag_bps_per_year"]) < 1e-6
    assert 2.0 in grid and grid[2.0]["sharpe_ratio"] <= grid[0.5]["sharpe_ratio"]


def test_metadata_coverage_uses_meta_csv(tmp_path: Path) -> None:
    artifact_dir = tmp_path / "artifacts"
    artifact_dir.mkdir()
    _write_equity(artifact_dir)

    meta_path = tmp_path / "meta.csv"
    pd.DataFrame(
        {
            "symbol": ["AAA"],
            "adv": [1_000_000],
            "spread_bps": [12.0],
            "borrow_fee_annual_bps": [150.0],
        }
    ).to_csv(meta_path, index=False)

    config = {
        "data_path": "ignored",
        "symbol": "AAA",
        "meta_path": str(meta_path),
        "exec": {"slippage": {"default_adv": 2_000_000.0, "default_spread_bps": 10.0}},
        "strategy": {"name": "MeanReversionStrategy", "params": {}},
    }
    cfg_path = artifact_dir / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(config), encoding="utf-8")

    trades = [
        {
            "timestamp": pd.Timestamp("2025-01-02").value,
            "symbol": "AAA",
            "qty": 100,
            "price": 10.0,
            "commission": 0.0,
            "slippage": 0.0,
        },
        {
            "timestamp": pd.Timestamp("2025-01-03").value,
            "symbol": "BBB",
            "qty": -50,
            "price": 11.0,
            "commission": 0.0,
            "slippage": 0.0,
        },
    ]
    (artifact_dir / "trades.jsonl").write_text(
        "\n".join(json.dumps(t) for t in trades), encoding="utf-8"
    )

    coverage = compute_metadata_coverage(artifact_dir)
    assert coverage["meta_source"].endswith("meta.csv")
    cov = coverage["coverage"]
    assert (
        0.6 <= cov["pct_notional_with_adv"] <= 0.7
    )  # majority of notional has metadata
    assert cov["pct_short_notional_with_borrow_fee"] == 0.0  # BBB missing borrow meta
    assert coverage["defaults"]["default_adv"] == 2_000_000.0


def test_summary_includes_robustness_section(tmp_path: Path) -> None:
    artifact_dir = tmp_path / "artifacts"
    artifact_dir.mkdir()
    _write_equity(artifact_dir)
    (artifact_dir / "trades.jsonl").write_text("", encoding="utf-8")
    (artifact_dir / "metrics.json").write_text(
        json.dumps({"sharpe_ratio": 1.0, "max_drawdown": 0.1, "total_turnover": 0.0}),
        encoding="utf-8",
    )
    (artifact_dir / "bootstrap.json").write_text("[]", encoding="utf-8")

    write_robustness_artifacts(artifact_dir)
    summary_path = tmp_path / "summary.md"
    generate_summary(artifact_dir, output_path=summary_path, factor_csv=None)
    text = summary_path.read_text(encoding="utf-8")
    assert "Cost & Metadata Robustness" in text
    assert "Cost sensitivity" in text
    assert "Metadata coverage" in text


def test_summary_flags_degenerate_run(tmp_path: Path) -> None:
    artifact_dir = tmp_path / "artifacts"
    artifact_dir.mkdir()
    _write_flat_equity(artifact_dir)
    (artifact_dir / "metrics.json").write_text(
        json.dumps(
            {
                "sharpe_ratio": 0.0,
                "max_drawdown": 0.0,
                "total_turnover": 0.0,
                "num_trades": 0,
            }
        ),
        encoding="utf-8",
    )
    summary_path = tmp_path / "summary.md"
    generate_summary(artifact_dir, output_path=summary_path, factor_csv=None)
    text = summary_path.read_text(encoding="utf-8")
    assert "Run is degenerate" in text
    assert "num_trades == 0" in text
    assert "Return variance is at most 1e-12" in text


def test_borrow_coverage_counts_only_added_shorts(tmp_path):
    pd.DataFrame(
        {
            "symbol": ["A"],
            "adv": [10000],
            "spread_bps": [2.0],
            "borrow_fee_annual_bps": [200.0],
        }
    ).to_csv(tmp_path / "meta.csv", index=False)
    (tmp_path / "config.yaml").write_text("meta_path: meta.csv\n")
    fills = [
        ("B", 8, 10),
        ("B", -6, 10),
        ("B", -4, 20),
        ("B", 2, 20),
        ("A", -6, 10),
        ("A", 1, 12),
    ]
    path = tmp_path / "trades.jsonl"
    rows = [
        dict(timestamp=i, symbol=s, qty=q, price=p) for i, (s, q, p) in enumerate(fills)
    ]
    path.write_text("\n".join(json.dumps(row) for row in rows))
    stats = compute_metadata_coverage(tmp_path)
    assert stats["totals"]["short_notional"] == 2 * 20 + 6 * 10
    assert stats["coverage"]["pct_short_notional_with_borrow_fee"] == 0.6
    assert stats["fallback_top"][0]["symbol"] == "B"
    assert stats["fallback_top"][0]["missing_borrow_trades"] == 1
    rows[2]["inventory"] = 0
    path.write_text("\n".join(json.dumps(row) for row in rows))
    with pytest.raises(ValueError, match="Inventory"):
        compute_metadata_coverage(tmp_path)


def test_a_cost_is_applied_once_at_its_exact_mark(tmp_path):
    # All three marks are on one day. The first return includes an opening loss.
    path = tmp_path / "equity_curve.csv"
    path.write_text("timestamp,equity,returns\n10,90,-0.1\n20,90,0\n30,180,1\n")
    trades = tmp_path / "trades.jsonl"
    fill = dict(timestamp=20, symbol="X", qty=-3, price=5, commission=1, slippage=-1)
    trades.write_text(json.dumps(fill))
    a = compute_cost_sensitivity(tmp_path, multipliers=(1.0, 2.0), periods_per_year=3)
    assert a["baseline"]["max_drawdown"] == pytest.approx(0.1)
    assert a["grid"][1]["final_equity"] == 176
    assert a["grid"][1]["max_drawdown"] == pytest.approx(0.14)
    assert a["grid"][1]["cagr"] == pytest.approx(0.76)
    with pytest.raises(ValueError, match="exhausts"):
        compute_cost_sensitivity(tmp_path, multipliers=(25.0,))
    trades.write_text(json.dumps({**fill, "timestamp": 21}))
    with pytest.raises(ValueError, match="corresponding"):
        compute_cost_sensitivity(tmp_path)
    trades.write_text("not a fill\n")
    with pytest.raises(ValueError):
        compute_cost_sensitivity(tmp_path)


def test_cost_table_uses_the_headline_flat_return_rule(tmp_path):
    from microalpha.metrics import compute_metrics

    marks = [{"timestamp": i, "equity": 100.0 * 1.0001**i} for i in range(1, 5)]
    headline = compute_metrics(marks, 0.0, initial_equity=100.0)
    headline["equity_df"].to_csv(tmp_path / "equity_curve.csv", index=False)
    (tmp_path / "trades.jsonl").touch()
    result = compute_cost_sensitivity(tmp_path)
    assert headline["sharpe_ratio"] == 0.0
    for row in [result["baseline"], *result["grid"]]:
        assert row["sharpe_ratio"] == headline["sharpe_ratio"]
        assert row["cagr"] == pytest.approx(headline["cagr"])
        assert row["mar"] == 0.0


def test_rounding_noise_cannot_turn_into_heroic_bootstrap_ratios(tmp_path):
    from microalpha.metrics import compute_metrics
    from microalpha.risk_stats import sharpe_stats
    from microalpha.runner import _persist_bootstrap

    marks = [{"timestamp": i, "equity": 100 * 1.0001**i} for i in range(1, 5)]
    headline = compute_metrics(marks, 0, initial_equity=100)
    assert headline["final_equity"] > 100
    path, stats = _persist_bootstrap(headline, tmp_path, simulations=12)
    assert json.loads(Path(path).read_text()) == []
    assert stats["bootstrap_samples"] == 0
    assert "bootstrap_nonpositive_share" not in stats
    outcomes = headline["equity_df"]["returns"]
    assert sharpe_stats(outcomes)["sharpe"] == 0
    # A wider spread still carries information even if a warning flags its size.
    assert sharpe_stats(pd.Series([0.0000995, 0.0001005]))["sharpe"] > 0
