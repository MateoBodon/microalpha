"""The independent audit must work without the repository's data checkout."""

from __future__ import annotations

import hashlib
import json
import math
import shutil
import statistics
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from microalpha.artifact_verify import verify_artifact_dir
from microalpha.market_case import _simulate, run_market_case
from microalpha.market_replay import _comparison
from microalpha.replay_challenge import synthetic_factors


@pytest.fixture(scope="module")
def fixture(tmp_path_factory):
    root = tmp_path_factory.mktemp("synthetic")
    source = root / "synthetic.csv"
    synthetic_factors(source)
    run_market_case(root / "report", input_path=source)
    return root / "report", source


def _bind(folder, filename):
    receipt = folder / "receipt.json"
    parsed = json.loads(receipt.read_bytes())
    parsed["artifacts"][filename] = hashlib.sha256(
        (folder / filename).read_bytes()
    ).hexdigest()
    receipt.write_text(json.dumps(parsed), encoding="utf-8")


def test_rehashed_corruptions_via_module_cli():
    run = subprocess.run(
        [sys.executable, "-m", "microalpha", "replay-test"],
        capture_output=True,
        text=True,
        check=True,
    )
    report = json.loads(run.stdout)
    assert report["clean_source_replay"] == "pass"
    assert report["v1_validator_rejections"] == 0
    assert len(set(report["rejected_fields"])) == report["faults"] == 16
    assert report["public_verifier_rejections"] == 16


def test_exact_source_and_ledger_have_different_evidence(fixture):
    folder, source = fixture
    full = verify_artifact_dir(folder, input_path=source)["replay"]
    partial = verify_artifact_dir(folder)["replay"]
    assert full["source_replayed"] and not partial["source_replayed"]
    assert not full["declared_reference_digest"]
    assert full["historical_paths_checked"] == 5
    assert full["annual_folds_checked"] == 2
    assert full["skipped_checks"] == partial["skipped_checks"] == []
    assert "input bytes" in " ".join(partial["outside_scope"])
    assert "input bytes" not in " ".join(full["outside_scope"])
    assert (
        full["selection"]["reported_p_value"]
        == json.loads((folder / "selection.json").read_bytes())["p_value"]
    )
    assert full["independent_fill_windows"] == full["observations"] == 521
    assert partial["independent_fill_windows"] == 500
    assert partial["independent_turnover_pairs"] == 499
    assert full["excess_sharpe"] == partial["excess_sharpe"]
    assert (
        full["paired_excess_sharpe_delta_95"]
        == partial["paired_excess_sharpe_delta_95"]
    )


def test_same_return_cannot_move_own_weight():
    factors = pd.DataFrame({"Mkt_RF": [0.009, -0.009] * 24, "RF": 0.0001})
    original = _simulate(factors, 21)
    factors.loc[40, "Mkt_RF"] = 0.12
    shocked = _simulate(factors, 21)
    assert np.array_equal(original.executed_weight[:41], shocked.executed_weight[:41])
    assert shocked.executed_weight[41] < original.executed_weight[41]


def test_cash_relative_scale_invariance_and_first_day_loss():
    risk = np.array([-0.10, 0.04, 0.02, 0.05] * 20)
    cash = np.array([0.002, 0.003, 0.004, 0.001] * 20)
    daily = pd.DataFrame(
        {
            "strategy_net": risk + cash,
            "market": risk + cash,
            "static_risk_matched": risk * 0.5 + cash,
            "rf": cash,
        }
    )
    report = _comparison(daily)
    expected = round(math.sqrt(252) * statistics.mean(risk) / statistics.stdev(risk), 6)
    assert set(report["excess_sharpe"].values()) == {expected}
    assert (
        report["total_return_ratio"]["market"]
        != report["total_return_ratio"]["static_risk_matched"]
    )
    assert report["drawdown_from_initial_capital"]["strategy_net"] == -0.098
    for pair in report["paired_excess_sharpe_delta_95"][
        "by_expected_block_sessions"
    ].values():
        assert pair["market"] == pair["static_risk_matched"] == [0.0, 0.0]


def test_constant_excess_returns_are_undefined():
    total = pd.DataFrame(
        {
            "strategy_net": [0.001] * 30,
            "market": [0.002] * 30,
            "static_risk_matched": [0.0015] * 30,
            "rf": [0.001] * 30,
        }
    )
    report = _comparison(total)
    assert set(report["excess_sharpe"].values()) == {None}
    json.dumps(report, allow_nan=False)


def test_cannot_change_calibration_and_just_replace_both_hashes(fixture, tmp_path):
    folder, original = fixture
    report = shutil.copytree(folder, tmp_path / "case")
    source = tmp_path / "other.csv"
    data = pd.read_csv(original)
    data.loc[:100, "Mkt_RF"] = 0.01
    data.to_csv(source, index=False)
    with pytest.raises(ValueError, match="input hash"):
        verify_artifact_dir(report, input_path=source)
    new_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    manifest = json.loads((folder / "data_manifest.json").read_bytes())
    receipt = json.loads((folder / "receipt.json").read_bytes())
    manifest["snapshot_sha256"] = receipt["input"]["sha256"] = new_hash
    (report / "data_manifest.json").write_text(json.dumps(manifest))
    (report / "receipt.json").write_text(json.dumps(receipt))
    _bind(report, "data_manifest.json")
    with pytest.raises(ValueError, match="static weight"):
        verify_artifact_dir(report, input_path=source)


def test_calibration_boundary_is_carried_not_reinitialized(fixture, tmp_path):
    folder, original = fixture
    report = shutil.copytree(folder, tmp_path / "case")
    ledger = pd.read_csv(report / "daily.csv")
    ledger.loc[0, "turnover"] = ledger.loc[0, "executed_weight"]
    ledger.to_csv(report / "daily.csv", index=False)
    _bind(report, "daily.csv")
    with pytest.raises(ValueError, match="source turnover"):
        verify_artifact_dir(report, input_path=original)


@pytest.mark.parametrize("field", ["schema", "summary", "date", "artifact"])
def test_rehashed_bad_metadata_fails(fixture, tmp_path, field):
    folder, _ = fixture
    report = shutil.copytree(folder, tmp_path / "case")
    if field == "date":
        ledger = pd.read_csv(report / "daily.csv")
        ledger.loc[1, "date"] = ledger.loc[0, "date"]
        ledger.to_csv(report / "daily.csv", index=False)
        _bind(report, "daily.csv")
    elif field == "summary":
        metrics = json.loads((folder / "metrics.json").read_bytes())
        metrics["strategy_net"]["sharpe"] += 2
        (report / "metrics.json").write_text(json.dumps(metrics))
        _bind(report, "metrics.json")
    else:
        document = json.loads((folder / "receipt.json").read_bytes())
        if field == "schema":
            document["schema_version"] = "unsupported"
        else:
            document["artifacts"].pop("daily.csv")
        (report / "receipt.json").write_text(json.dumps(document))
    with pytest.raises(ValueError, match="market"):
        verify_artifact_dir(report)


@pytest.mark.parametrize("name", ["p_value", "candidate_statistics"])
def test_rehashed_consistent_selection_records_still_fail(fixture, tmp_path, name):
    folder, source = fixture
    report = shutil.copytree(folder, tmp_path / "case")
    for filename in ["metrics.json", "selection.json"]:
        document = json.loads((report / filename).read_bytes())
        selection = document.get("selection_control", document)
        if name == "p_value":
            selection[name] = 0.001
        else:
            selection[name]["lookback_63"] -= 0.01
        (report / filename).write_text(json.dumps(document))
        _bind(report, filename)
    with pytest.raises(ValueError, match="selection p-value|source lookback_63"):
        verify_artifact_dir(report, input_path=source)


def _change(folder, filename, key, value):
    path = folder / filename
    doc = json.loads(path.read_bytes())
    ref = doc
    *parents, name = key.split(".")
    for parent in parents:
        ref = ref[parent]
    ref[name] = value
    path.write_text(json.dumps(doc), encoding="utf-8")
    _bind(folder, filename)


@pytest.mark.parametrize(
    ("key", "bad"),
    [
        ("strategy_net.annualized_return", 7.5),
        ("strategy_net.annualized_volatility", 4),
        ("strategy_net.max_drawdown", 0),
        ("strategy_gross.total_return", 1),
        ("stressed_5x_cost.calmar", 3),
        ("market.worst_day", 0),
        ("static_risk_matched.sharpe", True),
        ("costs.scenario.commission_bps", 70),
        ("costs.scenario.adv_notional_usd", 20),
        ("costs.annualized_cost", 1),
        ("costs.annualized_turnover", 0),
        ("costs.total_cost", 0),
        ("costs.maximum_participation", 1),
        ("costs.impact_total", 0),
        ("costs.half_spread_total", 0),
        ("costs.commission_total", 0),
        ("fixed_specification.execution_clock", "same_close"),
        ("fixed_specification.signal_clock", "open_t"),
        ("fixed_specification.selected_on_oos_performance", True),
        ("sample.calibration_start", "2031-02-03"),
        ("sample.walk_forward_folds", 12),
    ],
)
def test_rehashed_headline_fails_with_source(fixture, tmp_path, key, bad):
    folder, source = fixture
    report = shutil.copytree(folder, tmp_path / "case")
    _change(report, "metrics.json", key, bad)
    with pytest.raises(ValueError, match="market replay"):
        verify_artifact_dir(report, input_path=source)


@pytest.mark.parametrize(
    ("key", "bad"), [("start", "2014-01-01"), ("end", "2015-01-01")]
)
def test_rehashed_manifest_dates(fixture, tmp_path, key, bad):
    folder, source = fixture
    report = shutil.copytree(folder, tmp_path / "case")
    _change(report, "data_manifest.json", key, bad)
    with pytest.raises(ValueError, match="endpoints"):
        verify_artifact_dir(report)
    if key == "start":
        # Even when the manifest and metrics agree, a trusted source can refute both.
        _change(report, "metrics.json", "sample.calibration_start", bad)
        with pytest.raises(ValueError, match="input endpoints"):
            verify_artifact_dir(report, input_path=source)


@pytest.mark.parametrize(
    ("key", "bad"), [("cost", 1), ("strategy_return", 1), ("end", "2017-01-01")]
)
def test_rehashed_annual_fold(fixture, tmp_path, key, bad):
    folder, _ = fixture
    report = shutil.copytree(folder, tmp_path / "case")
    fold = pd.read_csv(report / "folds.csv")
    fold.loc[0, key] = bad
    fold.to_csv(report / "folds.csv", index=False)
    _bind(report, "folds.csv")
    with pytest.raises(ValueError, match="fold 2017"):
        verify_artifact_dir(report)


@pytest.mark.parametrize("capped", [True, False])
def test_zero_threshold_includes_all_draws(fixture, tmp_path, capped):
    _, original = fixture
    factors = pd.read_csv(original)
    source = tmp_path / "scaled.csv"
    report = tmp_path / "case"
    m = factors.Mkt_RF
    if capped:
        factors["Mkt_RF"] = m / 10
    else:
        factors["Mkt_RF"] = np.where(factors.date < "2017", m / 4, 2 * m + 0.002)
    factors["date"] = factors.date.str.replace("-", "/")
    factors.to_csv(source, index=False, float_format="%.10f")
    run_market_case(report, input_path=source)
    selection = json.loads((report / "selection.json").read_bytes())
    assert selection["observed_statistic"] == 0
    assert selection["p_value"] == 1
    replay = verify_artifact_dir(report, input_path=source)["replay"]
    assert replay["selection"]["possible_exceedances"] == [1999, 1999]
    if capped:
        assert not any(selection["distribution"])
        assert "low dispersion" in replay["skipped_checks"][0]
    else:
        assert max(selection["candidate_statistics"].values()) < -1.9
        assert not replay["skipped_checks"]
    # Deliberately count ties as misses instead of exceedances.
    bad = (1 + sum(x > 0 for x in selection["distribution"])) / 2000
    assert bad < 1
    _change(report, "selection.json", "p_value", bad)
    _change(report, "metrics.json", "selection_control.p_value", bad)
    for trusted in (source, None):
        with pytest.raises(ValueError, match="selection p-value"):
            verify_artifact_dir(report, input_path=trusted)


def test_positive_threshold_keeps_rounding_interval(fixture, tmp_path):
    folder, _ = fixture
    report = shutil.copytree(folder, tmp_path / "case")
    selection = json.loads((report / "selection.json").read_bytes())
    values = selection["distribution"]
    assert min(values) == 0 < selection["observed_statistic"]
    values[values.index(0)] = round(selection["observed_statistic"], 6)
    _change(report, "selection.json", "distribution", values)
    replay = verify_artifact_dir(report)["replay"]
    count = replay["selection"]["implied_exceedances"]
    assert replay["selection"]["possible_exceedances"] == [count, count + 1]
    for k in (count + 1, count + 2):
        _change(report, "selection.json", "p_value", (k + 1) / 2000)
        _change(report, "metrics.json", "selection_control.p_value", (k + 1) / 2000)
        if k == count + 1:
            verify_artifact_dir(report)
        else:
            with pytest.raises(ValueError, match="selection p-value"):
                verify_artifact_dir(report)


def test_v1_summary_excludes_initial_wealth_and_reports_low_dispersion():
    from microalpha.market_summary import _path

    # A first-day loss followed by positive daily returns sets no new v1 drawdown.
    path = np.array([-0.1] + [0.001] * 251)
    report = {
        "observations": 252,
        "annualized_return": 0.9 * 1.001**251 - 1,
        "total_return": 0.9 * 1.001**251 - 1,
        "annualized_volatility": 0.101,
        "max_drawdown": 0,
        "worst_day": -0.1,
        "calmar": 0,
        "sharpe": (0.251 - 0.1) / 0.101,
    }
    skipped = []
    _path("example", path, report, skipped)
    assert not skipped
    with pytest.raises(ValueError, match="max_drawdown"):
        _path("example", path, {**report, "max_drawdown": -0.1}, skipped)
    _path(
        "flat",
        np.zeros(252),
        {key: 0 if key != "observations" else 252 for key in report},
        skipped,
    )
    assert any(item.startswith("flat.sharpe: low dispersion") for item in skipped)
