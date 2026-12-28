"""Schedule support, training evidence and holdout isolation."""

import json
from pathlib import Path

import pandas as pd
import pytest
import yaml

from microalpha.engine import Engine
from microalpha.walkforward import _aggregate_selection_summary, run_walk_forward

ROOT = Path(__file__).resolve().parents[1]


def config():
    cfg = yaml.safe_load(
        (ROOT / "configs/wfv_flagship_sample.yaml").read_text(encoding="utf-8")
    )
    cfg["walkforward"]["end"] = "2020-09-10"
    cfg["grid"] = {"skip_months": [1, 2]}
    cfg["reality_check"]["samples"] = 19
    return cfg


def run(path, cfg):
    path.mkdir()
    source = path / "control.yaml"
    source.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    return run_walk_forward(str(source), override_artifacts_dir=str(path / "out"))


def test_immature_configuration_never_reaches_execution(tmp_path, monkeypatch):
    def unexpected(_):
        pytest.fail("ran an ineligible training strategy")

    monkeypatch.setattr(Engine, "run", unexpected)
    cfg = config()
    cfg["walkforward"].update(start="2019-01-02", end="2019-09-11")
    with pytest.raises(ValueError, match="No candidate"):
        run(tmp_path / "early", cfg)
    folder = next((tmp_path / "early/out").iterdir())
    fold = json.loads((folder / "folds.json").read_text(encoding="utf-8"))[0]
    assert fold["selection_status"] == "no_valid_candidates"
    assert [e["reasons"] for e in fold["grid_exclusions"]] == [
        ["insufficient_prior_history:0<148"],
        ["insufficient_prior_history:0<169"],
    ]
    assert json.loads((folder / "manifest.json").read_text(encoding="utf-8"))[
        "run_invalid"
    ]


def test_no_fill_strategy_cannot_win_selection(tmp_path):
    cfg = config()
    cfg["template"]["strategy"]["params"]["min_adv"] = 1e13
    with pytest.raises(ValueError, match="No candidate"):
        run(tmp_path / "flat", cfg)
    folder = next((tmp_path / "flat/out").iterdir())
    fold = json.loads((folder / "folds.json").read_text(encoding="utf-8"))[0]
    assert not fold["grid_summary"]
    assert all("no_training_fills" in e["reasons"] for e in fold["grid_exclusions"])


@pytest.mark.parametrize(
    "grid,pattern",
    [
        ({"skip_months": []}, "empty"),
        ({"top_frac": [0.350001, 0.350002]}, "Ambiguous"),
        ({"strict_daily": [False]}, "cannot change"),
    ],
)
def test_no_empty_aliased_or_clock_changing_grid(tmp_path, grid, pattern):
    cfg = config()
    cfg["grid"] = grid
    with pytest.raises(ValueError, match=pattern):
        run(tmp_path / "bad", cfg)


def test_no_partial_support_even_when_missing_fold_has_no_rows():
    x = {"model": "x", "sharpe_ratio": 10.0}
    y = {"model": "y", "sharpe_ratio": -1.0}
    summary = _aggregate_selection_summary([[x, y], [y], [x, y]])
    assert [s["model"] for s in summary if s["eligible"]] == ["y"]
    assert summary[1]["folds"] == [0, 2]
    missing = _aggregate_selection_summary([[x], [], [x]])
    assert missing[0]["folds"] == [0, 2] and not missing[0]["eligible"]


def test_late_prices_and_membership_cannot_change_selection(tmp_path):
    cfg = config()
    cfg["holdout"] = {"start": "2020-09-11", "end": "2020-12-21"}
    before = run(tmp_path / "first", cfg)
    # Reduce membership eligibility after October and
    # shock the closing series deep inside the separate holdout.
    template = cfg["template"]
    changed = tmp_path / "changed"
    changed.mkdir()
    for file in sorted((ROOT / template["data_path"]).glob("*.csv")):
        header, *rows = file.read_text(encoding="utf-8").splitlines()
        out = [header]
        for row in rows:
            values = row.split(",")
            if file.stem == "ALFA" and values[0] >= "2020-10-20":
                values[4] = str(float(values[4]) * 1.20)
            out.append(",".join(values))
        (changed / file.name).write_text("\n".join(out) + "\n", encoding="utf-8")
    template["data_path"] = str(changed)
    shock = run(tmp_path / "shock", cfg)
    params = template["strategy"]["params"]
    universe = pd.read_csv(ROOT / params["universe_path"])
    universe.loc[universe.date >= "2020-10-31", "adv_20"] = 0
    universe_path = tmp_path / "new.csv"
    universe.to_csv(universe_path, index=False)
    params["universe_path"] = str(universe_path)
    after = run(tmp_path / "second", cfg)
    for modified in (shock, after):
        assert (
            before["walkforward"]["selected_params"]
            == modified["walkforward"]["selected_params"]
        )
        for filename in (
            "metrics.json",
            "equity_curve.csv",
            "oos_returns.csv",
            "bootstrap.json",
        ):
            left = Path(before["artifacts_dir"]) / filename
            right = Path(modified["artifacts_dir"]) / filename
            assert left.read_bytes() == right.read_bytes()
        for label in ("grid_returns_path", "selection_summary_path", "trades_path"):
            assert (
                Path(before[label]).read_bytes() == Path(modified[label]).read_bytes()
            )

    def eligible(run):
        path = Path(run["artifacts_dir"]) / "holdout_filter_diagnostics.json"
        return [
            r["min_adv_pass"] for r in json.loads(path.read_text())["per_rebalance"]
        ]

    assert eligible(before) == eligible(shock) == [6, 6, 6]
    assert eligible(after) == [6, 0, 0]
    # An exit can take multiple attempts. Count selected names, not fills.
    assert (
        len({x["holdout_metrics"]["final_equity"] for x in (before, shock, after)}) == 3
    )
