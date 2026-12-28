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


@pytest.mark.parametrize("version", ["unsupported", "microalpha.audit-lab.v1"])
@pytest.mark.parametrize("graphics", [False, True])
def test_market_case_cannot_fall_back_to_hashes(fixture, tmp_path, version, graphics):
    folder, _ = fixture
    root = shutil.copytree(folder, tmp_path / "report")
    ledger = pd.read_csv(root / "daily.csv")
    ledger.loc[7, "commission"] = 0.017
    ledger.to_csv(root / "daily.csv", index=False)
    _bind(root, "daily.csv")
    receipt = root / "receipt.json"
    doc = json.loads(receipt.read_bytes())
    doc["schema_version"] = version
    if not graphics:
        for name in ("market_case.svg", "equity_drawdown.svg"):
            (root / name).unlink()
            del doc["artifacts"][name]
    receipt.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="market case schema"):
        verify_artifact_dir(root)


def test_partial_market_receipt_uses_files_as_well_as_names(fixture, tmp_path):
    folder, _ = fixture
    root = shutil.copytree(folder, tmp_path / "report")
    receipt = root / "receipt.json"
    doc = json.loads(receipt.read_bytes())
    doc["schema_version"] = "example.v1"
    doc["artifacts"] = {"data_lineage.svg": doc["artifacts"]["data_lineage.svg"]}
    for path in root.glob("*.svg"):
        if path.name != "data_lineage.svg":
            path.unlink()
    receipt.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="market case schema"):
        verify_artifact_dir(root)


def test_generic_receipt_names_the_scope(tmp_path):
    data = b"a generic report"
    (tmp_path / "report.txt").write_bytes(data)
    doc = {
        "schema_version": "example.v1",
        "artifacts": {"report.txt": hashlib.sha256(data).hexdigest()},
    }
    (tmp_path / "receipt.json").write_text(json.dumps(doc))
    result = verify_artifact_dir(tmp_path)
    assert result["status"] == "pass"
    assert result["verification_scope"] == "receipt_hashes_only"
    assert "replay" not in result
    with pytest.raises(ValueError, match="market case schema"):
        verify_artifact_dir(tmp_path, require_market=True)
    strict = subprocess.run(
        [
            sys.executable,
            "-m",
            "microalpha",
            "verify",
            str(tmp_path),
            "--require-market",
        ],
        capture_output=True,
        text=True,
    )
    assert strict.returncode != 0 and "market case schema" in strict.stderr


def test_cli_can_require_the_market_replay(fixture):
    folder, _ = fixture
    verified = subprocess.run(
        [sys.executable, "-m", "microalpha", "verify", str(folder), "--require-market"],
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(verified.stdout)
    assert payload["verification_scope"] == "market_replay"
    assert payload["replay"]["observations"] == 521


def test_draws_must_use_the_precision_assumed_by_the_bounds(fixture, tmp_path):
    folder, _ = fixture
    root = shutil.copytree(folder, tmp_path / "report")
    draws = json.loads((root / "selection.json").read_bytes())["distribution"]
    draws[0] += 1e-10
    _change(root, "selection.json", "distribution", draws)
    with pytest.raises(ValueError, match="selection distribution"):
        verify_artifact_dir(root)


def _near_zero_factors(source, last_return):
    factors = pd.DataFrame(
        {
            "date": pd.bdate_range("2016-01-01", periods=252).append(
                pd.bdate_range("2017-01-02", periods=252)
            ),
            "Mkt_RF": [0.02, -0.02] * 60 + [0.001, -0.001] * 192,
            "RF": 0.0,
        }
    )
    factors.loc[503, "Mkt_RF"] = last_return
    factors.to_csv(source, index=False, float_format="%.15f")


def test_printed_zero_can_be_a_positive_threshold(tmp_path):
    # All four strategies reach the cap. The benchmark had a volatile
    # calibration period and trades a smaller position. A tiny last-day
    # change survives studentization but disappears in the reported score.
    source, report = tmp_path / "factors.csv", tmp_path / "case"
    _near_zero_factors(source, -0.000999999999996)
    run_market_case(report, input_path=source)
    saved = json.loads((report / "selection.json").read_bytes())
    assert saved["observed_statistic"] == 0
    assert 0 < saved["p_value"] < 1
    positive = sum(x > 0 for x in saved["distribution"])
    assert 0 < positive < 1999
    for trusted in (None, source):
        audit = verify_artifact_dir(report, input_path=trusted)["replay"]
        assert audit["selection"]["possible_exceedances"] == [positive, 1999]
        assert any("printed zero" in x for x in audit["skipped_checks"])
    # Even the most favorable rounding cannot discard a printed positive.
    bad = positive / 2000
    _change(report, "selection.json", "p_value", bad)
    _change(report, "metrics.json", "selection_control.p_value", bad)
    with pytest.raises(ValueError, match="selection p-value"):
        verify_artifact_dir(report)


def test_signed_negative_zero_rules_out_positive_score(tmp_path):
    # Reverse the last perturbation in the positive-threshold test.
    source, report = tmp_path / "factors.csv", tmp_path / "case"
    _near_zero_factors(source, -0.001000000000004)
    run_market_case(report, input_path=source)
    saved = json.loads((report / "selection.json").read_bytes())
    assert saved["observed_statistic"] == 0 and saved["p_value"] == 1
    assert all(
        x == 0 and math.copysign(1, x) < 0
        for x in saved["candidate_statistics"].values()
    )
    for trusted in (source, None):
        result = verify_artifact_dir(report, input_path=trusted)["replay"]
        assert result["selection"]["possible_exceedances"] == [1999, 1999]
        assert not any("printed zero" in x for x in result["skipped_checks"])
    wrong = (1 + sum(x > 0 for x in saved["distribution"])) / 2000
    assert wrong < 1
    _change(report, "selection.json", "p_value", wrong)
    _change(report, "metrics.json", "selection_control.p_value", wrong)
    for trusted in (source, None):
        with pytest.raises(ValueError, match="selection p-value"):
            verify_artifact_dir(report, input_path=trusted)


def test_no_excess_market_move_can_make_different_weights_identical(tmp_path):
    source, report = tmp_path / "factors.csv", tmp_path / "case"
    _near_zero_factors(source, -0.001)
    frame = pd.read_csv(source)
    frame.loc[252:, "Mkt_RF"] = 0.0
    frame["RF"] = [0.0001, -0.00005] * 252
    frame.to_csv(source, index=False)
    run_market_case(report, input_path=source)
    ledger = pd.read_csv(report / "daily.csv")
    assert (ledger["turnover"] == 0).all()
    assert (ledger["strategy_net"] == ledger["static_risk_matched"]).all()
    saved = json.loads((report / "selection.json").read_bytes())
    assert saved["p_value"] == 1 and not any(saved["distribution"])
    result = verify_artifact_dir(report, input_path=source)["replay"]
    assert result["selection"]["possible_exceedances"] == [1999, 1999]
    saved["distribution"][0] = 1.0
    _change(report, "selection.json", "distribution", saved["distribution"])
    _change(report, "selection.json", "p_value", 0.001)
    _change(report, "metrics.json", "selection_control.p_value", 0.001)
    with pytest.raises(ValueError, match="selection p-value"):
        verify_artifact_dir(report, input_path=source)


def test_reader_replays_the_recorded_trials():
    """Each rendered edit has a clean source cell and an actual check outcome."""
    import runpy
    from pathlib import Path

    run = subprocess.run(
        [sys.executable, "-m", "microalpha", "replay-test", "--details"],
        capture_output=True,
        text=True,
        check=True,
    )
    trace = json.loads(run.stdout)
    assert trace["observations"] == 521
    assert trace["clean_source_replay"] == "pass"
    assert trace["session"] == "2017-03-03"
    assert len(trace["cases"]) == 16
    assert len(trace["original_window"]) == 10
    for case in trace["cases"]:
        assert case["original"] == trace["original_window"][-1][case["field"]]
        assert case["altered"] != case["original"]
        assert not case["v1_rejected"]
        assert case["replay_rejected"] and case["first_disagreement"]
    assert (
        trace["original_window"][-2]["decision_weight"] == trace["cases"][0]["original"]
    )
    script = Path(__file__).resolve().parents[1] / "scripts" / "build_replay_reader.py"
    build = runpy.run_path(str(script))["build"]
    html = build(trace)
    assert html.count('<th scope="row">') == 16
    assert "{{" not in html
    trace["cases"][-1]["replay_rejected"] = False
    with pytest.raises(ValueError, match="inconsistent trial"):
        build(trace)


def test_seeded_source_replay_in_cli(fixture):
    report, source = fixture
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "microalpha",
            "verify",
            str(report),
            "--input",
            str(source),
            "--resample-seed",
            "20260715",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    replay = json.loads(run.stdout)["replay"]
    assert replay["selection_draws_regenerated"]
    assert replay["resampling"] == {
        "assumed_seed": 20260715,
        "positive_threshold_printed_as_zero": False,
        "ordered_maxima_matched": 1999,
        "exceedances_before_rounding": replay["selection"]["implied_exceedances"],
        "interval_resamples": 999,
        "interval_endpoints_matched": 4,
    }
    assert "original seed" in " ".join(replay["outside_scope"])


def test_unchanged_count_can_mask_a_reordered_distribution(fixture, tmp_path):
    report, source = fixture
    copied = shutil.copytree(report, tmp_path / "reordered")
    old = json.loads((copied / "selection.json").read_bytes())
    dist = old["distribution"]
    other = next(i for i, x in enumerate(dist) if x != dist[0])
    dist[0], dist[other] = dist[other], dist[0]
    _change(copied, "selection.json", "distribution", dist)
    result = verify_artifact_dir(copied, input_path=source)["replay"]
    assert not result["selection_draws_regenerated"]
    assert result["selection"]["reported_p_value"] == old["p_value"]
    with pytest.raises(ValueError, match="seeded maximum differs at draw 0"):
        verify_artifact_dir(copied, input_path=source, resample_seed=20260715)


def test_seed_and_intervals_are_separate_checks(fixture, tmp_path):
    report, source = fixture
    with pytest.raises(ValueError, match="input file"):
        verify_artifact_dir(report, resample_seed=20260715)
    with pytest.raises(ValueError, match="nonnegative integer"):
        verify_artifact_dir(report, input_path=source, resample_seed=-1)
    with pytest.raises(ValueError, match="seeded maximum differs"):
        verify_artifact_dir(report, input_path=source, resample_seed=20260716)
    copied = shutil.copytree(report, tmp_path / "intervals")
    _change(copied, "metrics.json", "uncertainty.sharpe_95_ci", [-0.5, 0.5])
    assert verify_artifact_dir(copied, input_path=source)["status"] == "pass"
    with pytest.raises(ValueError, match="uncertainty intervals"):
        verify_artifact_dir(copied, input_path=source, resample_seed=20260715)


def test_seeded_replay_uses_supplied_nondefault_seed(fixture, tmp_path):
    _, source = fixture
    report = tmp_path / "seeded"
    run_market_case(report, input_path=source, seed=17)
    result = verify_artifact_dir(report, input_path=source, resample_seed=17)["replay"]
    assert result["resampling"]["assumed_seed"] == 17
    with pytest.raises(ValueError, match="seeded maximum differs"):
        verify_artifact_dir(report, input_path=source, resample_seed=20260715)


@pytest.mark.parametrize("amplitude", [0.001, 0.0011])
def test_seeded_replay_preserves_near_zero_reduction_order(tmp_path, amplitude):
    # Three positive then three negative returns sum to zero in real arithmetic.
    # v1 can retain a tiny positive raw score. Reversing one rounding step in
    # calibration or summing one column at a time can change the tie count.
    source, report = tmp_path / "symmetric.csv", tmp_path / "symmetric"
    _near_zero_factors(source, -0.001)
    frame = pd.read_csv(source)
    frame.loc[252:, "Mkt_RF"] = ([amplitude] * 3 + [-amplitude] * 3) * 42
    frame.to_csv(source, index=False, float_format="%.15f")
    run_market_case(report, input_path=source)
    stored = json.loads((report / "selection.json").read_bytes())
    assert stored["observed_statistic"] == 0
    replay = verify_artifact_dir(report, input_path=source, resample_seed=20260715)[
        "replay"
    ]
    seed = replay["resampling"]
    assert seed["positive_threshold_printed_as_zero"] == (stored["p_value"] < 1)
    assert (
        seed["exceedances_before_rounding"]
        == replay["selection"]["implied_exceedances"]
    )
    assert not any("exact selection count" in s for s in replay["skipped_checks"])
    wrong = 1.0 if stored["p_value"] < 1 else 0.9995
    _change(report, "selection.json", "p_value", wrong)
    _change(report, "metrics.json", "selection_control.p_value", wrong)
    with pytest.raises(ValueError, match="seeded exceedance|selection p-value"):
        verify_artifact_dir(report, input_path=source, resample_seed=20260715)


def test_endpoints_at_the_sixth_decimal():
    from microalpha.replay_draws import _bounds

    # Algebraically equivalent interpolations can round to different endpoints.
    sample = [0.001956] * 25 + [0.002026] * 974
    assert _bounds(sample) == [
        round(float(np.quantile(sample, p)), 6) for p in (0.025, 0.975)
    ]


def test_near_cap_compares_gaps_before_ill_conditioned_scores(tmp_path):
    # Exposures agree to about ten decimal places, with a nonzero daily
    # difference. The t statistic can move by several millionths just from
    # choosing when to subtract the two rounded binary64 returns.
    source, report = tmp_path / "cap.csv", tmp_path / "cap"
    _near_zero_factors(source, -0.001)
    frame = pd.read_csv(source)
    a = 0.005982479809641
    frame["Mkt_RF"] = [a, -a] * 60 + [0.001, -0.001] * 66 + [0.00105, -0.00095] * 126
    frame.to_csv(source, index=False, float_format="%.15f")
    run_market_case(report, input_path=source)
    for seed in (None, 20260715):
        result = verify_artifact_dir(report, input_path=source, resample_seed=seed)
        replay = result["replay"]
        assert (
            sum(
                "low dispersion precludes" in check
                for check in replay["skipped_checks"]
            )
            == 4
        )
        assert replay["selection_draws_regenerated"] is (seed is not None)
    # The smaller lookback remains the winner, so only the score check
    # can detect this otherwise consistent edit to a secondary candidate.
    saved = json.loads((report / "selection.json").read_bytes())
    changed = round(saved["candidate_statistics"]["lookback_63"] - 0.0001, 12)
    key = "candidate_statistics.lookback_63"
    _change(report, "selection.json", key, changed)
    _change(report, "metrics.json", "selection_control." + key, changed)
    with pytest.raises(ValueError, match="source lookback_63 ordered statistic"):
        verify_artifact_dir(report, input_path=source)


@pytest.mark.parametrize(
    ("last", "false_statistic"),
    [
        (-0.000999999999996, -0.0),
        (-0.000999999999996, -1e-12),
        (-0.001000000000004, 0.0),
    ],
)
def test_no_seed_needed_to_check_a_rehashed_score_sign(tmp_path, last, false_statistic):
    source, report = tmp_path / "factors.csv", tmp_path / "case"
    _near_zero_factors(source, last)
    run_market_case(report, input_path=source)
    selection = json.loads((report / "selection.json").read_bytes())
    scores = selection["candidate_statistics"]
    assert all(
        x == 0 and math.copysign(1, x) != math.copysign(1, false_statistic)
        for x in scores.values()
    )
    for filename, prefix in (
        ("selection.json", ""),
        ("metrics.json", "selection_control."),
    ):
        _change(
            report,
            filename,
            prefix + "candidate_statistics",
            dict.fromkeys(scores, false_statistic),
        )
        _change(report, filename, prefix + "p_value", 1.0)
    # Both selection records and their hashes agree; the source disagrees.
    verify_artifact_dir(report)
    for seed in (None, 20260715):
        with pytest.raises(ValueError, match="source lookback_21 ordered statistic"):
            verify_artifact_dir(report, input_path=source, resample_seed=seed)


def test_source_resolves_a_tie_between_rounded_scores(tmp_path):
    source, report = tmp_path / "factors.csv", tmp_path / "case"
    _near_zero_factors(source, -0.000999999999996)
    run_market_case(report, input_path=source)
    selection = json.loads((report / "selection.json").read_bytes())
    assert selection["best_candidate"] == "lookback_21"
    _change(report, "selection.json", "best_candidate", "lookback_126")
    _change(report, "metrics.json", "selection_control.best_candidate", "lookback_126")
    verify_artifact_dir(report)
    with pytest.raises(ValueError, match="source best candidate"):
        verify_artifact_dir(report, input_path=source)


def test_generator_floor_never_writes_negative_zero(tmp_path):
    source, report = tmp_path / "factors.csv", tmp_path / "case"
    _near_zero_factors(source, -0.001000000000004)
    run_market_case(report, input_path=source)
    saved = json.loads((report / "selection.json").read_bytes())
    assert saved["observed_statistic"] == 0
    draws = saved["distribution"]
    _change(report, "selection.json", "observed_statistic", -0.0)
    _change(report, "metrics.json", "selection_control.observed_statistic", -0.0)
    with pytest.raises(ValueError, match="max statistic"):
        verify_artifact_dir(report)
    _change(report, "selection.json", "observed_statistic", 0.0)
    _change(report, "metrics.json", "selection_control.observed_statistic", 0.0)
    draws[draws.index(0)] = -0.0
    _change(report, "selection.json", "distribution", draws)
    with pytest.raises(ValueError, match="selection distribution"):
        verify_artifact_dir(report)
