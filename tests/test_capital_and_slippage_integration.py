from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest
import yaml

from microalpha.runner import run_from_config


def setup_case(tmp_path: Path, target: float) -> Path:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    idx = pd.date_range("2025-02-01", periods=6, freq="D")
    df = pd.DataFrame(
        {
            "close": [100, 102, 101, 103, 104, 105],
            "volume": [1_000, 1_200, 1_100, 1_300, 1_250, 1_400],
        },
        index=idx,
    )
    df.to_csv(data_dir / "SPY.csv")

    cfg = {
        "data_path": str(data_dir),
        "symbol": "SPY",
        "cash": 100_000.0,
        "seed": 42,
        "exec": {
            "type": "vwap",
            "slices": 2,
            "commission": 0.0,
            "slippage": {"type": "volume", "impact": 0.0005},
        },
        "strategy": {
            "name": "MeanReversionStrategy",
            "params": {"lookback": 2, "z_threshold": 0.5},
        },
        "capital_policy": {
            "type": "volatility_scaled",
            "lookback": 3,
            "target_dollar_vol": target,
            "min_qty": 1,
        },
        "artifacts_dir": str(tmp_path / "artifacts"),
    }

    cfg_path = tmp_path / "cfg.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg))

    return cfg_path


def test_legacy_quadratic_impact_can_exhaust_the_account(tmp_path: Path) -> None:
    # Keep the original stress input. Its first order costs 0.0005 × 831²
    # above the close per share, more than the entire account in aggregate.
    path = setup_case(tmp_path, 2_500.0)
    with pytest.raises(ValueError, match="finite and positive"):
        run_from_config(str(path))
    folder = next((tmp_path / "artifacts").iterdir())
    fill = json.loads((folder / "trades.jsonl").read_text().splitlines()[0])
    assert fill["qty"] == 831
    assert fill["price"] == pytest.approx(103 + 0.0005 * 831**2)
    assert fill["cash"] + 831 * 103 < 0
    assert json.loads((folder / "manifest.json").read_text())["run_invalid"] is True
    report = json.loads((folder / "integrity.json").read_text())
    assert not report["ok"] and report["details"]["equity_min"] < 0
    assert not (folder / "metrics.json").exists()


def test_run_supports_capital_policy_and_volume_slippage(tmp_path: Path) -> None:
    # Exercise the same rule at 1% of the stress case's dollar-volatility
    # target, where the account can cover the quadratic execution charges.
    cfg_path = setup_case(tmp_path, 25.0)
    result = run_from_config(str(cfg_path))
    trades_path = Path(result["trades_path"])
    assert trades_path.exists()

    metrics_path = Path(result["metrics"]["metrics_path"])
    assert metrics_path.exists()

    trades = pd.DataFrame(
        [json.loads(line) for line in trades_path.read_text().splitlines()]
    )
    assert trades.iloc[0]["qty"] == 8
    assert trades.iloc[0]["price"] == pytest.approx(103 + 0.0005 * 8**2)
    metrics = json.loads(metrics_path.read_text())
    assert metrics["slippage_total"] == pytest.approx(
        0.0005 * sum(abs(q) ** 3 for q in trades.qty)
    )
    assert metrics["final_equity"] > 0
