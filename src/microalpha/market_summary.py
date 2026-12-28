"""Reconcile v1 headline and annual summaries to the rounded market ledger."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

# Slightly outward bounds on the half-unit rounding errors in the v1 exports.
_DAILY = 5.01e-10
_SUMMARY = 5.01e-7
_PATHS = {
    "strategy_net": "strategy_net",
    "strategy_gross": "gross_return",
    "market": "market",
    "static_risk_matched": "static_risk_matched",
    "stressed_5x_cost": "stressed_return_5x_cost",
}


def _number(key: str, value: Any) -> None:
    if (
        isinstance(value, (bool, np.bool_))
        or not isinstance(value, (float, int, np.number))
        or not math.isfinite(value)
    ):
        raise ValueError(f"market replay: {key} must be a finite number")


def _within(
    key: str, value: Any, low: float, high: float, margin: float = _SUMMARY
) -> None:
    _number(key, value)
    if not (
        math.isfinite(low)
        and math.isfinite(high)
        and low - margin <= value <= high + margin
    ):
        raise ValueError(f"market replay: {key} outside ledger bounds")


def _growth(values: np.ndarray) -> tuple[float, float, float]:
    """Total, annualized and v1 drawdown for a path with positive wealth."""
    logs: np.ndarray = np.cumsum(np.log1p(values))
    # v1 begins at the first close. Every peak-to-trough growth factor
    # is a product of consecutive positive factors. Its minimum, like
    # terminal wealth, is nondecreasing in each daily return.
    worst = float(np.min(logs - np.maximum.accumulate(logs)))
    return (
        math.expm1(logs[-1]),
        math.expm1(logs[-1] * 252 / len(values)),
        math.expm1(worst),
    )


def _path(
    name: str,
    values: np.ndarray,
    report: dict[str, Any],
    skipped: list[str],
    *,
    annual_only: bool = False,
) -> None:
    n = len(values)
    if n < 2 or values.min() <= -1 + _DAILY:
        raise ValueError(f"market replay: insufficient or insolvent path {name}")

    def check(field: str, lo: float, hi: float) -> None:
        _within(f"{name}.{field}", report[field], lo, hi)

    low, high = (_growth(values + shift) for shift in (-_DAILY, _DAILY))
    check("annualized_return", low[1], high[1])
    # The sample standard deviation is the norm of a centered vector
    # divided by sqrt(n-1). Centering cannot increase the error norm.
    sd = float(np.std(values, ddof=1))
    err = _DAILY * math.sqrt(n / (n - 1))
    if not annual_only or "sharpe" in report:
        if sd > 1e-8:
            ratio = math.sqrt(252) * float(values.mean()) / sd
            width = (math.sqrt(252) * _DAILY + abs(ratio) * err) / (sd - err)
            check("sharpe", ratio - width, ratio + width)
        else:
            _number(f"{name}.sharpe", report["sharpe"])
            skipped.append(f"{name}.sharpe: low dispersion in rounded returns")
    if annual_only:
        return
    _within(f"{name}.observations", report["observations"], n, n, 0.0)
    check("total_return", low[0], high[0])
    check(
        "annualized_volatility",
        math.sqrt(252) * (sd - err),
        math.sqrt(252) * (sd + err),
    )
    check("max_drawdown", low[2], high[2])
    worst = float(values.min())
    check("worst_day", worst - _DAILY, worst + _DAILY)
    if high[2] < 0:
        bounds = [r / abs(d) for r in (low[1], high[1]) for d in (low[2], high[2])]
        check("calmar", min(bounds), max(bounds))
    elif low[2] == 0:
        check("calmar", 0.0, 0.0)
    else:
        _number(f"{name}.calmar", report["calmar"])
        skipped.append(f"{name}.calmar: drawdown indistinguishable from zero")


def _sum(
    name: str, reported: Any, values: pd.Series, *, annualize: bool = False
) -> None:
    scale = 252 / len(values) if annualize else 1.0
    center = math.fsum(values) * scale
    width = _DAILY * len(values) * scale
    _within(name, reported, center - width, center + width)


def verify_summaries(
    daily: pd.DataFrame,
    metrics: dict[str, Any],
    folds: pd.DataFrame,
    skipped: list[str],
) -> None:
    for key, column in _PATHS.items():
        _path(key, daily[column].to_numpy(float), metrics[key], skipped)
    costs = metrics["costs"]
    for column in ("commission", "half_spread", "impact", "total_cost"):
        key = column if column == "total_cost" else f"{column}_total"
        _sum(key, costs[key], daily[column])
    _sum("annualized_cost", costs["annualized_cost"], daily.total_cost, annualize=True)
    _sum(
        "annualized_turnover",
        costs["annualized_turnover"],
        daily.turnover,
        annualize=True,
    )
    peak = float(daily.participation.max())
    _within("maximum_participation", costs["maximum_participation"], peak, peak, _DAILY)

    groups = daily.groupby(daily.date.str[:4])
    if (
        len(folds) != len(groups)
        or len(groups) != metrics["sample"]["walk_forward_folds"]
    ):
        raise ValueError("market replay: fold count")
    for (year, rows), fold in zip(groups, folds.to_dict("records")):
        label = f"fold {year}"
        if (fold["fold"], fold["start"], fold["end"], fold["observations"]) != (
            int(year),
            rows.date.iloc[0],
            rows.date.iloc[-1],
            len(rows),
        ):
            raise ValueError(f"market replay: {label} calendar")
        for key, column in (
            ("strategy", "strategy_net"),
            ("market", "market"),
            ("static", "static_risk_matched"),
        ):
            annual = {"annualized_return": fold[f"{key}_return"]}
            if key == "strategy":
                annual["sharpe"] = fold["strategy_sharpe"]
            _path(
                f"{label} {key}",
                rows[column].to_numpy(float),
                annual,
                skipped,
                annual_only=True,
            )
        _sum(f"{label} turnover", fold["turnover"], rows.turnover)
        _sum(f"{label} cost", fold["cost"], rows.total_cost)
