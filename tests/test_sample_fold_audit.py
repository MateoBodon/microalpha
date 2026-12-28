"""Confront the independent cash replay with both original and altered outputs."""

from __future__ import annotations

import json
import shutil
from decimal import Decimal
from pathlib import Path

import pytest

from microalpha.walkforward import run_walk_forward
from scripts.audit_sample_folds import verify
from tests.fold_reference import verify_reference

SOURCE = Path(__file__).resolve().parents[1] / "configs/wfv_flagship_sample.yaml"


@pytest.fixture(scope="module")
def sample(tmp_path_factory):
    folder = tmp_path_factory.mktemp("rolling")
    runs = {}
    for mode in ("ioc", "market"):
        source = folder / f"{mode}.yaml"
        raw = SOURCE.read_text(encoding="utf-8")
        source.write_text(
            raw.replace('limit_mode: "ioc"', f'limit_mode: "{mode}"'), encoding="utf-8"
        )
        r = run_walk_forward(str(source), override_artifacts_dir=str(folder / mode))
        runs[mode] = Path(r["artifacts_dir"])
    return runs


def test_synthetic_ledgers_reconcile_at_both_prices(sample):
    a = verify(sample["ioc"], "ioc")
    b = verify(sample["market"], "market")
    assert len(a["daily"]) == len(b["daily"]) == 315
    for mode, audit in (("ioc", a), ("market", b)):
        ref = verify_reference(sample[mode], mode)
        assert ref["index"] == pytest.approx(
            float(audit["summary"]["index"]), abs=1e-10
        )
        assert ref["training_returns"] == 3808 and ref["test_returns"] == 315
        assert len(audit["folds"]) == 7
        assert audit["summary"]["training_scores"] == 28
        assert audit["summary"]["borrow_cost_total"] > 0
        assert audit["summary"]["commission_total"] > 0
        assert audit["summary"]["fills"] == sum(f["fills"] for f in audit["folds"])
    assert a["summary"]["slippage_total"] == 0 < b["summary"]["slippage_total"]
    assert a["summary"]["fixed_fills_index"] < a["summary"]["index"]
    assert b["summary"]["fixed_fills_index"] == b["summary"]["index"]
    assert a["summary"]["extra_cost_fixed_fills"] > 0
    assert b["summary"]["extra_cost_fixed_fills"] == 0
    for prior, first in zip(a["daily"][44::45], a["daily"][45::45]):
        assert first["local"] == Decimal(1_000_000)
        assert prior["index"] == first["index"]


@pytest.mark.parametrize(
    "field,delta",
    [
        ("cash", 0.01),
        ("price", 0.01),
        ("slippage", 0.01),
        ("inventory", 1),
        ("qty", 0.25),
        ("commission", 0.01),
        ("timestamp", -86_400_000_000_000),
    ],
)
def test_altered_fill_rejected(sample, tmp_path, field, delta):
    copy = shutil.copytree(sample["ioc"], tmp_path / "run")
    path = copy / "trades.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])
    first[field] += delta
    lines[0] = json.dumps(first)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(ValueError):
        verify(copy, "ioc")


@pytest.mark.parametrize(
    "source,column,replace",
    [
        ("equity_curve", "local_equity", "1000001"),
        ("equity_curve", "equity", "nan"),
        ("equity_curve", "fold_id", "2"),
        ("equity_curve", "gross_exposure", "0.02"),
        ("oos_returns", "returns", "0.08"),
        ("grid_returns", "phase", "test"),
        ("grid_returns", "value", "0.04"),
        ("grid_returns", "timestamp", "2035-05-22 00:00:00"),
    ],
)
def test_altered_series_rejected(sample, tmp_path, source, column, replace):
    copy = shutil.copytree(sample["ioc"], tmp_path / "run")
    file = copy / f"{source}.csv"
    lines = file.read_text(encoding="utf-8").splitlines()
    index = lines[0].split(",").index(column)
    row = lines[1].split(",")
    row[index] = replace
    lines[1] = ",".join(row)
    file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(ValueError):
        verify(copy, "ioc")


@pytest.mark.parametrize(
    "case",
    [
        "time",
        "winner",
        "duplicate",
        "out-of-order",
        "extra",
        "nonfinite",
        "borrow",
        "config",
    ],
)
def test_altered_evidence_rejected(sample, tmp_path, case):
    copy = shutil.copytree(sample["market"], tmp_path / "run")
    if case == "config":
        with pytest.raises(ValueError):
            verify(copy, "ioc")
        return
    if case in {"time", "winner"}:
        path = copy / "folds.json"
        records = json.loads(path.read_text(encoding="utf-8"))
        if case == "time":
            decision = records[0]["filter_diagnostics"]["per_rebalance"][0]
            decision["snapshot_date"] = decision["decision_at"][:10]
        else:
            records[-1]["best_params"]["top_frac"] = 0.1
        path.write_text(json.dumps(records), encoding="utf-8")
    elif case in {"out-of-order", "extra"}:
        path = copy / "trades.jsonl"
        lines = path.read_text(encoding="utf-8").splitlines()
        if case == "out-of-order":
            lines[0], lines[-1] = lines[-1], lines[0]
        else:
            row = json.loads(lines[-1])
            row["timestamp"] += 365 * 86_400_000_000_000
            lines.append(json.dumps(row))
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    else:
        path = copy / "metrics.json"
        text = path.read_text(encoding="utf-8")
        if case == "duplicate":
            text = text.replace("{", '{"num_trades": 2,', 1)
        elif case == "nonfinite":
            text = text.replace("{", '{"noise": NaN,', 1)
        else:
            payload = json.loads(text)
            payload["borrow_cost_total"] += 0.01
            text = json.dumps(payload)
        path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError):
        verify(copy, "market")


def test_separate_holdout_agrees_with_an_independent_replay(sample, tmp_path):
    import statistics
    from collections import Counter
    from datetime import date, timedelta

    from tests.fold_reference import replay, rows

    cfg = SOURCE.with_name("wfv_flagship_sample_holdout.yaml")
    outcome = run_walk_forward(str(cfg), override_artifacts_dir=str(tmp_path / "runs"))
    folder = Path(outcome["artifacts_dir"])
    assert len(outcome["folds"]) == 5
    for name in (
        "equity_curve.csv",
        "oos_returns.csv",
        "trades.jsonl",
        "grid_returns.csv",
    ):
        payload = (folder / name).read_bytes()
        assert payload and (sample["ioc"] / name).read_bytes().startswith(payload)
    # Rank using the same first five training panels that the seven-window
    # oracle checked. Do not use test or holdout returns for selection.
    checked = verify_reference(sample["ioc"], "ioc")
    assert checked["training_returns"] == 3808
    full = json.loads((sample["ioc"] / "folds.json").read_text(encoding="utf-8"))
    scores = {}
    for fold in full[:5]:
        for entry in fold["grid_summary"]:
            params = entry["params"]
            key = (params["skip_months"], params["top_frac"])
            scores.setdefault(key, []).append(entry["sharpe_ratio"])
    assert len(scores) == 4 and all(len(v) == 5 for v in scores.values())
    skip, top = max(scores, key=lambda k: statistics.mean(scores[k]))
    assert outcome["walkforward"]["selected_params"] == {
        "top_frac": top,
        "skip_months": skip,
    }
    start, end = date(2021, 7, 1), date(2021, 11, 24)
    span = (end - start).days + 1
    stats = Counter()
    expected, trades = replay(start, span, skip, top, "ioc", stats)
    assert not stats
    observed = rows(folder / "holdout_returns.csv")
    calendar = [start + timedelta(i) for i in range(span)]
    dates = [d for d in calendar if d.weekday() < 5]
    assert len(observed) == len(dates) == 105
    assert [int(r["timestamp"]) for r in observed] == [
        (d - date(1970, 1, 1)).days * 86400000000000 for d in dates
    ]
    assert [float(r["returns"]) for r in observed] == pytest.approx(
        expected, rel=0, abs=1e-12
    )
    recorded = [
        json.loads(v)
        for v in (folder / "holdout_trades.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert len(recorded) == len(trades) == 44
    for (day, symbol, qty, price), row in zip(trades, recorded, strict=True):
        ns = (date.fromisoformat(day) - date(1970, 1, 1)).days * 86400000000000
        assert (ns, symbol, qty) == (row["timestamp"], row["symbol"], row["qty"])
        assert price == pytest.approx(row["price"], rel=0, abs=1e-10)
    assert outcome["holdout_metrics"]["observations"] == 105
    assert outcome["metrics"]["observations"] == 225


def test_reader_uses_the_audited_accounts_only(sample):
    from scripts.build_fold_reader import render

    a, b = (verify(sample[mode], mode) for mode in ("ioc", "market"))
    page = render(a, b)
    assert "{{" not in page and str(sample["ioc"].parent) not in page
    assert "<script src=" not in page.lower()
    for value in (
        "$932,556.45",
        "+7.23%",
        "$5,782.36",
        "$6,056.35",
        "89.92",
        "89.40",
        "89.22",
    ):
        assert value in page
    series = json.loads(page.split("const series = ", 1)[1].split(";", 1)[0])
    events = json.loads(page.split("const events = ", 1)[1].split(";", 1)[0])
    assert len(series) == 315 and len(events) == 14
    for row, left, right in zip(series, a["daily"], b["daily"], strict=True):
        assert row[0] == left["date"] == right["date"]
        assert row[1] == pytest.approx(float(left["local"]), abs=0.0051, rel=0)
        assert row[2:] == pytest.approx(
            [
                float(left["index"]),
                float(left["fixed_fills_index"]),
                float(right["index"]),
            ],
            abs=0.00000051,
            rel=0,
        )
    assert [event[2] for event in events] == sorted({e[2] for e in events})
    for universe, previous, decision, first, second in events:
        assert universe < decision and previous < decision < first < second
    with pytest.raises(ValueError, match="wrong comparison"):
        render(b, a)


@pytest.mark.parametrize(
    "change", ["p-value", "draw-range", "training-session", "exclusion"]
)
def test_forged_training_summary_is_rejected(sample, tmp_path, change):
    run = shutil.copytree(sample["ioc"], tmp_path / "copy")
    target = run / (
        "reality_check.json" if change in {"p-value", "draw-range"} else "folds.json"
    )
    doc = json.loads(target.read_text(encoding="utf-8"))
    if change == "p-value":
        doc["folds"][1]["p_value"] = 0
    elif change == "draw-range":
        doc["folds"][2]["draw_offset"] = 800
    elif change == "training-session":
        doc[3]["grid_summary"][0]["observations"] = 135
    else:
        doc[4]["grid_exclusions"] = [{"reason": "low performance"}]
    target.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ValueError):
        verify(run, "ioc")


def test_reader_replays_draws_even_if_an_edit_preserves_the_p_value(sample, tmp_path):
    from scripts.build_fold_reader import check_draws

    for folder in sample.values():
        draws = check_draws(folder)
        assert draws["checked_training_draws"] == 5600
        assert draws["largest_draw_error"] <= 1e-10
    run = shutil.copytree(sample["ioc"], tmp_path / "reordered")
    path = run / "bootstrap.json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    j = next(j for j in range(1, 800) if abs(saved[j] - saved[0]) > 0.01)
    saved[0], saved[j] = saved[j], saved[0]
    path.write_text(json.dumps(saved), encoding="utf-8")
    # Reordering within a window preserves every exceedance count.
    verify(run, "ioc")
    with pytest.raises(ValueError, match="training maxima differ in window 1"):
        check_draws(run)
