"""Explicit, predeclared financing and strict calendar assumptions."""

from pathlib import Path

import pandas as pd
import pytest

from microalpha.allocators import budgeted_allocator
from microalpha.config_wfv import WalkForwardWindow
from microalpha.market_metadata import load_symbol_meta

HEADER = "symbol,adv,borrow_fee_annual_bps,spread_bps"
VALUES = "AAA,2300000,25,5"
ROW = HEADER + "\n" + VALUES + "\n"


@pytest.mark.parametrize(
    "csv",
    [
        ROW + "AAA,2000000,10,6\n",
        ROW + "aaa,2000000,10,6\n",
        HEADER + ",date\n" + VALUES + ",2030-01-01\n",
        HEADER + ",adv\n" + VALUES + ",1300000\n",
        "symbol,adv\nAAA,1000000\n",
        ROW.replace("2300000", "0"),
        ROW.replace(",5\n", ",0\n"),
        HEADER + ",volatility_bps\n" + VALUES + ",0\n",
        ROW.replace("25", "-1"),
        ROW.replace("25", "NaN"),
        ROW.replace("25", "inf"),
        ROW.replace("AAA", "BBB"),
        ROW.replace(",5\n", ",\n"),
        ROW.replace("AAA", ""),
        HEADER + ",volatility_bps\n" + VALUES + ",-0.1\n",
    ],
)
def test_strict_metadata_rejects_ambiguous_costs(tmp_path: Path, csv):
    path = tmp_path / "assumptions.csv"
    path.write_text(csv, encoding="utf-8")
    with pytest.raises(ValueError):
        load_symbol_meta(path, required_symbols=["AAA"])


def test_legacy_metadata_still_optional(tmp_path):
    path = tmp_path / "costs.csv"
    path.write_text("symbol,adv\naaa,100000\n", encoding="utf-8")
    assert load_symbol_meta(path)["AAA"].spread_bps is None
    path.write_text(ROW, encoding="utf-8")
    assert load_symbol_meta(path, required_symbols=["AAA"]) == load_symbol_meta(path)


@pytest.mark.parametrize("n", [False, True, 1.5])
def test_window_schema_requires_day_counts(n):
    with pytest.raises(ValueError):
        WalkForwardWindow(
            start="2020-01-02", end="2021-06-30", training_days=189, testing_days=n
        )


def test_allocator_cannot_hide_failed_shrinkage_in_strict_mode():
    # A single observation cannot estimate covariance. The legacy opt-in
    # fallback should be distinguishable from a genuine equal allocation.
    labels = ["AAA", "BBB"]
    matrix = pd.DataFrame([[1, 0], [0, 1]], columns=labels, index=labels)
    prices = pd.DataFrame([[1, 1]], columns=labels)
    kwargs = dict(
        signals={"AAA": 1.0, "BBB": 1.0}, cov=matrix, risk_model="lw", returns=prices
    )
    assert list(budgeted_allocator(**kwargs)) == [0.5, 0.5]
    with pytest.raises(ValueError, match="two observations"):
        budgeted_allocator(**kwargs, fallback_to_equal=False)
