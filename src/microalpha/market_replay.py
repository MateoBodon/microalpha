"""Independent checks for v1 Market Risk Case reports.

Replay the published contracts, *without* calling the generator's simulator,
metrics, or selection code. Market and strategy returns share the same cash
series. All comparisons use the same dates, including the first evaluated day.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
import statistics
from datetime import date
from pathlib import Path
from typing import Any, Iterator

import numpy as np
import pandas as pd

from .market_summary import verify_summaries
from .replay_draws import _scores, _v1_paths, replay_draws

# Public input fingerprint recorded in docs/assets/market_case/data_manifest.json.
_REFERENCE = "61b7167569a7fbf86a5b1ac1e3b6a6d2843eccf72f88be33c99d2d9c0fe1fc71"  # pragma: allowlist secret
_FILES = {
    "daily.csv",
    "metrics.json",
    "data_manifest.json",
    "artifact_schema.json",
    "selection.json",
    "folds.csv",
    "market_case.svg",
    "equity_drawdown.svg",
    "data_lineage.svg",
}
_COLUMNS = {
    "turnover",
    "commission",
    "half_spread",
    "impact",
    "total_cost",
    "participation",
    "realized_vol_at_decision",
    "decision_weight",
    "executed_weight",
    "gross_return",
    "net_return",
    "stressed_return_5x_cost",
    "strategy_net",
    "market",
    "static_risk_matched",
    "mkt_rf",
    "rf",
}
_SERIES = ("strategy_net", "market", "static_risk_matched")


def _require(condition: Any, message: str) -> None:
    if not condition:
        raise ValueError(f"market replay: {message}")


def _check(name: str, observed: Any, expected: Any, tolerance: Any = 2e-9) -> None:
    ok = np.isclose(observed, expected, rtol=0, atol=tolerance)
    if not np.all(ok):
        raise ValueError(
            f"market replay: {name} mismatch at offset {np.flatnonzero(~ok)[0]}"
        )


def _ratio(x: np.ndarray) -> np.ndarray:
    """Annualized sample ratio. Zero dispersion has no defined Sharpe."""
    deviation = x.std(axis=-2, ddof=1)
    mean = x.mean(axis=-2)
    return np.divide(
        math.sqrt(252) * mean,
        deviation,
        out=np.full_like(mean, np.nan),
        where=deviation > 1e-14,
    )


def _paired_indices(n: int, length: int) -> Iterator[np.ndarray]:
    """Yield the verifier's circular stationary blocks in the original draw order."""
    rng = np.random.default_rng([20260715, length])
    columns = np.arange(n)
    for _ in range(32):
        starts = rng.random((32, n)) < (1.0 / length)
        starts[:, 0] = True
        last = np.maximum.accumulate(np.where(starts, columns, 0), axis=1)
        origin = rng.integers(n, size=(32, n))
        yield (np.take_along_axis(origin, last, axis=1) + columns - last) % n


def _paired_intervals(excess: np.ndarray) -> dict[str, Any]:
    """Circular stationary bootstrap. One index path per draw for all columns."""
    report = {}
    for length in (5, 15, 60):
        draws = []
        for indices in _paired_indices(len(excess), length):
            ratios = _ratio(excess[indices])
            draws.append(ratios[:, :1] - ratios[:, 1:])
        delta = np.concatenate(draws)
        # Do not quietly omit degenerate draws.
        report[str(length)] = {
            name: (
                np.quantile(series, [0.025, 0.975]).round(6).tolist()
                if np.isfinite(series).all()
                else None
            )
            for name, series in zip(_SERIES[1:], delta.T)
        }
    return report


def _comparison(daily: pd.DataFrame) -> dict[str, Any]:
    total = daily[list(_SERIES)].to_numpy(dtype=float)
    excess = total - daily[["rf"]].to_numpy(dtype=float)
    wealth = np.vstack([np.ones(3), np.cumprod(1.0 + total, axis=0)])
    drawdowns = (wealth / np.maximum.accumulate(wealth, axis=0) - 1).min(axis=0)

    def summary(vector: np.ndarray) -> dict[str, float | None]:
        return {
            name: round(float(val), 6) if math.isfinite(val) else None
            for name, val in zip(_SERIES, vector)
        }

    return {
        "total_return_ratio": summary(_ratio(total)),
        "excess_sharpe": summary(_ratio(excess)),
        "drawdown_from_initial_capital": summary(drawdowns),
        "paired_excess_sharpe_delta_95": {
            "method": "stationary_percentile_strategy_minus_benchmark",
            "draws": 1024,
            "by_expected_block_sessions": _paired_intervals(excess),
        },
    }


def _strictly_negative(scores: dict[str, float]) -> bool:
    # Python preserves the sign when a tiny negative rounds to -0.0.
    # A single unsigned zero, in contrast, can hide a positive score.
    return all(math.copysign(1.0, score) < 0 for score in scores.values())


def _selection(
    root: Path, metrics: dict[str, Any], daily: pd.DataFrame, skipped: list[str]
) -> tuple[dict[str, float], dict[str, Any]]:
    selection = json.loads((root / "selection.json").read_bytes())
    distribution = selection.pop("distribution")
    _require(all(type(x) in (float, int) for x in distribution), "non-numeric draw")
    values = np.asarray(distribution, dtype=float)
    _require(
        json.dumps(selection, sort_keys=True)
        == json.dumps(metrics["selection_control"], sort_keys=True),
        "selection summary",
    )
    stats = selection["candidate_statistics"]
    _require(
        selection["num_candidates"] == len(stats) == 4
        and set(stats) == {f"lookback_{n}" for n in (21, 42, 63, 126)}
        and selection["num_observations"] == len(daily)
        and selection["test"] == "centered_synchronous_max_statistic"
        and selection["null"] == "no_candidate_outperforms_benchmark"
        and selection["benchmark"] == "explicit_return_series"
        and selection["method"] == "stationary"
        and selection["block_length"] == 15
        and selection["null_centered"] is True
        and selection["synchronous_resampling"] is True,
        "selection design",
    )
    _require(
        values.shape == (1999,)
        and selection["num_bootstrap"] == 1999
        and np.isfinite(values).all()
        and not np.signbit(values).any()
        and all(round(float(x), 6) == x for x in distribution)
        and all(
            type(x) in (float, int) and math.isfinite(x)
            for x in [
                *stats.values(),
                selection["observed_statistic"],
                selection["p_value"],
            ]
        ),
        "selection distribution",
    )
    _require(
        all(round(x, 12) == x for x in stats.values()), "selection statistic precision"
    )
    observed = max(0.0, max(stats.values()))
    _require(
        selection["observed_statistic"] == observed
        and math.copysign(1.0, selection["observed_statistic"]) > 0,
        "max statistic",
    )
    _require(
        stats[selection["best_candidate"]] == max(stats.values()), "best candidate"
    )
    # The generator counts ties *before* it rounds scores to twelve
    # decimals and simulated maxima to six. A strictly negative best
    # score proves the zero floor bound. A printed zero need not.
    margin = 5e-7 + 5.01e-13
    if _strictly_negative(stats):
        minimum = maximum = len(values)
    else:
        minimum = int(np.count_nonzero(values >= observed + margin))
        maximum = int(np.count_nonzero(values >= observed - margin))
    p = selection["p_value"]
    _require(0 < p <= 1, "selection p-value range")
    count = round(p * 2000) - 1
    _require(
        p == (1 + count) / 2000 and minimum <= count <= maximum,
        "selection p-value",
    )
    if observed == 0 and not values.any():
        # Neither a positive threshold nor a single positive draw is
        # visible. Do not certify a claim of strict separation here.
        _require(p == 1, "selection p-value unsupported by all-zero draws")
    delta = (daily.strategy_net - daily.static_risk_matched).to_numpy(float)
    sigma = np.std(delta, ddof=1)
    if sigma > 1e-8:
        t = math.sqrt(len(delta)) * delta.mean() / sigma
        error = (math.sqrt(len(delta)) + abs(t)) * 1.01e-9 / (sigma - 1.01e-9)
        _check("primary differential statistic", stats["lookback_21"], t, error)
    else:
        skipped.append(
            "lookback_21 from ledger: low dispersion in rounded differentials"
        )
    return stats, {
        "observed_statistic": observed,
        "reported_p_value": p,
        "implied_exceedances": count,
        "possible_exceedances": [minimum, maximum],
        "draws": len(values),
    }


def _source_replay(
    source: Path,
    manifest: dict[str, Any],
    daily: pd.DataFrame,
    static: float,
    stats: dict[str, float],
    winner: str,
    skipped: list[str],
) -> tuple[bool, bytes, bool]:
    """Check four rules and pass the same verified bytes to optional seeded replay."""
    raw = source.read_bytes()
    _require(
        hashlib.sha256(raw).hexdigest() == manifest["snapshot_sha256"], "input hash"
    )
    source_rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    fields = list(source_rows.fieldnames or ())
    _require(
        len(fields) == len(set(fields))
        and ["date", *[k for k in fields if k != "date"]] == manifest["columns"],
        "input columns",
    )
    records = sorted(
        (
            date.fromisoformat(row["date"].replace("/", "-")),
            float(row["Mkt_RF"]),
            float(row["RF"]),
        )
        for row in source_rows
    )
    dates, factors, cash = zip(*records)
    _require(
        len(set(dates)) == len(dates) == manifest["rows"],
        "input row count or duplicates",
    )
    _require(
        np.isfinite([factors, cash]).all() and np.max(np.abs(factors)) <= 0.25,
        "invalid input returns",
    )
    _require(
        (dates[0].isoformat(), dates[-1].isoformat())
        == (manifest["start"], manifest["end"]),
        "input endpoints",
    )
    split = sum(d.year < 2017 for d in dates)
    _require(split >= 252 and len(records) - split == len(daily), "input split")
    _require(
        [d.isoformat() for d in dates[split - 1 :]]
        == [daily.signal_available_date.iloc[0], *daily.date],
        "input calendar",
    )
    _check("mkt_rf", daily.mkt_rf, factors[split:], 5.01e-10)
    _check("rf", daily.rf, cash[split:], 5.01e-10)
    calibration_vol = statistics.stdev(factors[:split]) * math.sqrt(252)
    _require(calibration_vol > 0, "degenerate calibration")
    weight = min(1.5, 0.1 / calibration_vol)
    _check("static weight", static, weight, 5.01e-7)
    _check(
        "static_risk_matched",
        daily.static_risk_matched,
        np.array(cash[split:]) + weight * np.array(factors[split:]),
        5.01e-10,
    )
    # Three successive windows give the prior fill, current fill and next decision.
    # The first reported turnover therefore includes the carried calibration position.
    vol = np.array(
        [
            math.sqrt(252) * statistics.pstdev(factors[i - 21 : i])
            for i in range(split - 1, len(records) + 1)
        ]
    )
    w = 0.1 / np.maximum(vol, 0.1 / 1.5)
    _check("source volatility", daily.realized_vol_at_decision, vol[2:])
    _check("source decision", daily.decision_weight, w[2:])
    _check("source exposure", daily.executed_weight, w[1:-1])
    _check("source turnover", daily.turnover, np.abs(np.diff(w[:-1])))
    # All four observed candidate statistics can be independently reconstructed.
    zero_differentials = True
    widths = (21, 42, 63, 126)
    ordered, _ = _v1_paths(raw, len(daily))
    scores = _scores(ordered)
    for column, n in enumerate(widths):
        history = np.lib.stride_tricks.sliding_window_view(np.asarray(factors), n)
        trailing = history[split - 1 - n : -1]
        exposure = 0.1 / np.maximum(trailing.std(axis=1) * math.sqrt(252), 0.1 / 1.5)
        orders = np.abs(np.diff(exposure))
        costs = orders * (0.000085 + 0.001 * np.sqrt(orders / 20000))
        market = np.asarray(factors[split:])
        # Exact structural identity only. No tolerance can turn a small
        # positive statistic into a known tie. Different weights earn the
        # same return when the excess market return and turnover are zero.
        if orders.any() or not np.all((exposure[1:] == weight) | (market == 0)):
            zero_differentials = False
        delta = (exposure[1:] - weight) * market - costs
        sigma = delta.std(ddof=1)
        t = math.sqrt(len(delta)) * delta.mean() / sigma if sigma > 0 else 0
        field = f"lookback_{n}"
        if sigma <= 1e-8 and (sigma > 0 or stats[field] != 0):
            # Very similar portfolios can differ by much less than a ledger
            # unit. Subtracting their returns before standardizing can amplify
            # one ulp. Compare the daily gaps and the stored v1 statistic
            # separately, without relaxing the regular score tolerance.
            _check(
                f"source {field} gaps", ordered[:, column], delta, np.finfo(float).eps
            )
            skipped.append(
                f"source {field}: low dispersion precludes the independent ratio. "
                "Checked daily differences and the v1 calculation order."
            )
        else:
            _check(f"source {field}", stats[field], t, 1e-7)
        # Numeric equality and the ordinary tolerance both ignore a forged
        # minus sign on zero. Check the generator's signed, printed result
        # wherever that tolerance could conceal the side of the floor.
        exact = round(float(scores[column]), 12)
        if sigma <= 1e-8 or min(abs(exact), abs(stats[field])) <= 1e-7:
            _require(
                stats[field] == exact
                and math.copysign(1.0, stats[field]) == math.copysign(1.0, exact),
                f"source {field} ordered statistic",
            )
    # The winning column is chosen before rounding. Equal printed scores
    # need not share a rank, and exact ties use the first column.
    _require(
        winner == f"lookback_{widths[int(np.argmax(scores))]}", "source best candidate"
    )
    return zero_differentials, raw, bool(scores.max() <= 0.0)


def replay_market(
    root: Path,
    receipt: dict[str, Any],
    source: Path | None = None,
    *,
    resample_seed: int | None = None,
) -> dict[str, Any]:
    """Verify v1 ledger semantics, with optional exact calibration-source replay."""
    _require(set(receipt["artifacts"]) == _FILES, "incomplete artifact list")
    schema = json.loads((root / "artifact_schema.json").read_bytes())
    _require(
        set(schema["required_artifacts"]) == _FILES - {"artifact_schema.json"},
        "schema artifact list",
    )
    manifest = json.loads((root / "data_manifest.json").read_bytes())
    _require(
        manifest["snapshot_sha256"] == receipt["input"]["sha256"]
        and re.fullmatch(r"[a-f0-9]{64}", manifest["snapshot_sha256"]),
        "input digest disagreement",
    )
    metrics = json.loads((root / "metrics.json").read_bytes())
    spec = metrics["fixed_specification"]
    _require(
        metrics["schema_version"] == schema["$id"] == receipt["schema_version"]
        and metrics["study"] == "fixed_market_volatility_targeting"
        and metrics["investment_claim"] == "none"
        and metrics["claim_boundary"] == receipt["claim_boundary"]
        and manifest["schema_version"] == "microalpha.data-manifest.v1"
        and manifest["return_units"] == "decimal daily research-portfolio returns"
        and manifest["availability_rule"]
        == "a date-t factor return is available only after date-t close and can affect exposure at t+1",
        "unexpected market metadata",
    )
    _require(
        spec["selected_on_oos_performance"] is False
        and spec["signal_clock"] == "close_t"
        and spec["execution_clock"] == "next_session_t_plus_1"
        and (
            spec["lookback_sessions"],
            spec["maximum_exposure"],
            spec["target_volatility"],
        )
        == (21, 1.5, 0.10),
        "unexpected market specification",
    )
    _require(
        metrics["costs"]["scenario"]
        == {
            "aum_usd": 1_000_000,
            "adv_notional_usd": 20_000_000_000,
            "commission_bps": 0.35,
            "half_spread_bps": 0.5,
            "impact_eta_bps": 10.0,
        },
        "cost scenario",
    )
    sample = metrics["sample"]
    daily = pd.read_csv(root / "daily.csv")
    _require(
        set(daily) == _COLUMNS | {"date", "signal_available_date"},
        "unexpected daily schema",
    )
    _require(
        np.isfinite(daily[sorted(_COLUMNS)].to_numpy(float)).all(),
        "nonfinite daily value",
    )
    _require(len(daily) == sample["oos_observations"] >= 252, "sample size")
    dates = [date.fromisoformat(d) for d in daily.date]
    _require(
        dates == sorted(set(dates)) and dates[0].year >= 2017,
        "unordered or duplicate dates",
    )
    _require(
        [daily.date.iloc[0], daily.date.iloc[-1]]
        == [sample["oos_start"], sample["oos_end"]],
        "sample dates",
    )
    _require(
        daily.signal_available_date.tolist()
        == [sample["calibration_end"], *daily.date.iloc[:-1]],
        "decision must be the previous observation",
    )
    start, end = (
        date.fromisoformat(sample[f"calibration_{side}"]) for side in ("start", "end")
    )
    _require(
        start < end < date(2017, 1, 1)
        and manifest["start"] == sample["calibration_start"]
        and manifest["end"] == sample["oos_end"]
        and type(manifest["rows"]) is int
        and 252 <= manifest["rows"] - len(daily) <= (end - start).days + 1,
        "calibration or manifest endpoints",
    )
    static = metrics["static_risk_matched"]["weight"]
    _require(
        type(static) in (float, int) and 0 < static <= 1.5, "invalid static exposure"
    )
    skipped: list[str] = []
    stats, selection = _selection(root, metrics, daily, skipped)
    rebuilt = (
        _source_replay(
            source,
            manifest,
            daily,
            static,
            stats,
            metrics["selection_control"]["best_candidate"],
            skipped,
        )
        if source is not None
        else None
    )
    if rebuilt is not None and rebuilt[0]:
        # All paths have identical returns and no turnover.
        # Every differential and resampled maximum is identically zero.
        draws = selection["draws"]
        _require(
            all(score == 0 for score in stats.values())
            and selection["implied_exceedances"] == draws
            and selection["possible_exceedances"][0] == 0,
            "selection p-value or distribution for identical returns",
        )
        selection["possible_exceedances"] = [draws, draws]
    elif rebuilt is not None and rebuilt[2]:
        draws = selection["draws"]
        _require(
            selection["implied_exceedances"] == draws,
            "selection p-value at source zero floor",
        )
        selection["possible_exceedances"] = [draws, draws]
    elif (
        resample_seed is None
        and max(stats.values()) == 0
        and not _strictly_negative(stats)
    ):
        skipped.append(
            "exact selection count: a printed zero can conceal a positive threshold"
        )
    m = daily.mkt_rf.to_numpy(float)
    _require(np.max(np.abs(m)) <= 0.25, "market factor units")
    rf = daily.rf.to_numpy(float)
    vol = daily.realized_vol_at_decision.to_numpy(float)
    decisions = daily.decision_weight.to_numpy(float)
    w = daily.executed_weight.to_numpy(float)
    turnover = daily.turnover.to_numpy(float)
    _require(
        np.all(
            (w >= 0) & (w <= 1.5) & (vol >= 0) & (turnover >= 0) & (turnover <= 1.5)
        ),
        "weight, volatility or turnover bounds",
    )
    # Nine decimal CSV rounding. A 0.5e-9 input error moves annualized
    # volatility by at most sqrt(252)*0.5e-9 and a capped weight by 22.5*0.5e-9.
    windows = np.lib.stride_tricks.sliding_window_view(m, 21)
    _check(
        "realized_vol_at_decision",
        vol[20:],
        np.std(windows, axis=1) * math.sqrt(252),
        9e-9,
    )
    _check("decision_weight", decisions, 0.1 / np.maximum(vol, 0.1 / 1.5), 1.3e-8)
    _check("executed_weight", w[1:], decisions[:-1], 0.0)
    _check("turnover", turnover[1:], np.abs(np.diff(w)))
    participation = turnover / 20000
    components = {
        "commission": 0.000035 * turnover,
        "half_spread": 0.00005 * turnover,
        "impact": 0.001 * turnover * np.sqrt(participation),
    }
    for key, values in components.items():
        _check(key, daily[key], values, 5.1e-10)
    cost = sum(components.values())
    gross = rf + w * m
    _check("participation", daily.participation, participation, 5.1e-10)
    _check("total_cost", daily.total_cost, cost, 5.1e-10)
    for key, values in {
        "gross_return": gross,
        "net_return": gross - cost,
        "strategy_net": gross - cost,
        "stressed_return_5x_cost": gross - 5 * cost,
        "market": rf + m,
    }.items():
        _check(key, daily[key], values)
    _check(
        "static_risk_matched",
        daily.static_risk_matched,
        rf + static * m,
        2e-9 + 5.01e-7 * np.abs(m),
    )
    folds = pd.read_csv(root / "folds.csv")
    verify_summaries(daily, metrics, folds, skipped)
    omitted = [
        "publisher identity, source availability and executable prices",
        "generator provenance, narrative claims and graphics",
    ]
    seeded = {}
    if resample_seed is not None:
        _require(rebuilt is not None, "seeded replay requires an input file")
        assert rebuilt is not None
        seeded["resampling"] = replay_draws(
            raw=rebuilt[1],
            n=len(daily),
            seed=resample_seed,
            selection=json.loads((root / "selection.json").read_bytes()),
            uncertainty=metrics["uncertainty"],
        )
        omitted.append("choice of original seed and raw unrounded generator draws")
    else:
        omitted.insert(
            0, "regeneration of selection draws and original confidence intervals"
        )
    if source is None:
        omitted.extend(
            [
                "input bytes, calibration history and static weight estimation",
                "initial windows and secondary candidate statistics",
            ]
        )
    return {
        "selection": selection,
        "historical_paths_checked": 5,
        "annual_folds_checked": len(folds),
        "skipped_checks": skipped,
        "outside_scope": omitted,
        "observations": len(daily),
        "declared_reference_digest": manifest["snapshot_sha256"] == _REFERENCE,
        "source_replayed": source is not None,
        "candidate_statistics_from_source": len(stats) if source else 0,
        "selection_draws_regenerated": resample_seed is not None,
        **seeded,
        "independent_decision_windows": len(daily) if source else len(daily) - 20,
        "independent_fill_windows": len(daily) if source else len(daily) - 21,
        "independent_turnover_pairs": len(daily) if source else len(daily) - 22,
        **_comparison(daily),
    }
