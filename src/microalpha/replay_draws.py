"""Independent, seeded replay of the two stored v1 bootstrap summaries.

The receipt does not bind a seed. The caller must supply a specific assumption.
We share the generator's public random-stream contract, but none of its code.
"""

from __future__ import annotations

import io
import json
import math
from collections.abc import Iterator
from typing import Any

import numpy as np
import pandas as pd


def _paths(n: int, seed: int, count: int) -> Iterator[np.ndarray]:
    """Replay circular runs, including the transition after the last index."""
    rng = np.random.Generator(np.random.PCG64(seed))
    for _ in range(count):
        # Mark restart positions. Between restarts the index just advances.
        starts = [(0, int(rng.integers(n)))]
        for boundary in range(1, n + 1):
            if rng.random() < 1 / 15:
                starts.append((boundary, int(rng.integers(n))))
        result: np.ndarray = np.arange(n)
        for j, (offset, start) in enumerate(starts):
            stop = starts[j + 1][0] if j + 1 < len(starts) else n
            result[offset:stop] += start - offset
        yield result % n


def _v1_paths(raw: bytes, n: int) -> tuple[np.ndarray, np.ndarray]:
    """Mirror v1 numerical ordering after the separate source and ledger checks.

    A different parser, rolling variance algorithm or operation order can move
    a score across zero even when the independent ledger reconstruction passes.
    Preserve the original float parser and use time-major candidate columns.
    """
    table = pd.read_csv(io.BytesIO(raw), parse_dates=["date"]).sort_values("date")
    excess = table["Mkt_RF"]
    cash = table["RF"].to_numpy(dtype=float)[-n:]
    market = excess.to_numpy(dtype=float)[-n:]
    calibration = float(excess.iloc[:-n].std(ddof=1)) * math.sqrt(252)
    static = cash + min(1.5, 0.1 / calibration) * market
    candidates = []
    for width in (21, 42, 63, 126):
        volatility = excess.rolling(width).std(ddof=0).to_numpy() * math.sqrt(252)
        # Include the last pre-test position to recover the first turnover.
        with np.errstate(divide="ignore"):
            positions = np.clip(0.1 / volatility[-n - 2 : -1], 0.0, 1.5)
        traded = np.abs(np.diff(positions))
        gross = cash + positions[1:] * market
        participation = traded * 1_000_000 / 20_000_000_000
        fee = traded * 0.35 / 10000
        spread = traded * 0.50 / 10000
        impact = traded * (10.0 * np.sqrt(participation)) / 10000
        candidates.append(gross - (fee + spread + impact))
    gaps = np.column_stack(candidates) - static[:, None]
    if not np.isfinite(gaps).all():
        raise ValueError("market replay: nonfinite differential in seeded paths")
    return gaps, candidates[0]


def _scores(changes: np.ndarray) -> np.ndarray:
    """Reduce the four columns together in C order, as v1 did before rounding."""
    matrix = np.ascontiguousarray(changes)
    sigma = matrix.std(axis=0, ddof=1)
    numerator = math.sqrt(len(matrix)) * matrix.mean(axis=0)
    return np.divide(numerator, sigma, out=np.zeros(4), where=sigma > 0)


def _bounds(samples: list[float]) -> list[float]:
    # v1 rounds each resample first. The endpoints use linear interpolation.
    endpoints: np.ndarray = np.quantile(samples, [0.025, 0.975])
    return [round(float(q), 6) for q in endpoints]


def replay_draws(
    *,
    raw: bytes,
    n: int,
    selection: dict[str, Any],
    uncertainty: dict[str, Any],
    seed: int,
) -> dict[str, int | bool]:
    """Require exact agreement at reported precision and the pre-rounding count."""
    if type(seed) is not int or seed < 0:
        raise ValueError("market replay: a nonnegative integer seed is required")
    differentials, primary = _v1_paths(raw, n)
    scores = _scores(differentials)
    observed = max(0.0, float(scores.max()))
    observed_fields = {
        f"lookback_{width}": round(float(s), 12)
        for width, s in zip((21, 42, 63, 126), scores)
    }
    if (
        json.dumps(observed_fields, sort_keys=True)
        != json.dumps(selection["candidate_statistics"], sort_keys=True)
        or selection["best_candidate"] != list(observed_fields)[int(np.argmax(scores))]
        or round(observed, 12) != selection["observed_statistic"]
    ):
        raise ValueError("market replay: seeded candidate statistics differ")
    centered = differentials - differentials.mean(axis=0)
    exceedances = 0
    for i, sample in enumerate(_paths(n, seed, 1999)):
        score = max(0.0, float(_scores(centered[sample]).max()))
        if round(score, 6) != selection["distribution"][i]:
            raise ValueError(f"market replay: seeded maximum differs at draw {i}")
        exceedances += int(score >= observed)
    if (1 + exceedances) / 2000 != selection["p_value"]:
        raise ValueError("market replay: seeded exceedance count differs")

    # The historical report used total returns with a zero hurdle here.
    # The newer cash-relative comparison is a separate calculation.
    ratios, growth = [], []
    for dates in _paths(n, seed + 1, 999):
        x = primary[dates]
        if not np.isfinite(x).all() or np.any(x <= -1):
            raise ValueError("market replay: invalid return in seeded interval")
        sigma = float(x.std(ddof=1))
        ratio = float(x.mean()) / sigma * math.sqrt(252) if sigma else 0.0
        gain = float(np.prod(1 + x) - 1)
        annual = (1.0 + gain) ** (1.0 / (n / 252)) - 1.0
        ratios.append(round(ratio, 6))
        growth.append(round(annual, 6))
    expected = {
        "method": "stationary_block_bootstrap",
        "draws": 999,
        "block_length": 15,
        "sharpe_95_ci": _bounds(ratios),
        "annualized_return_95_ci": _bounds(growth),
    }
    if json.dumps(uncertainty, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError("market replay: seeded uncertainty intervals differ")
    return {
        "assumed_seed": seed,
        "positive_threshold_printed_as_zero": observed > 0 and round(observed, 12) == 0,
        "ordered_maxima_matched": 1999,
        "exceedances_before_rounding": exceedances,
        "interval_resamples": 999,
        "interval_endpoints_matched": 4,
    }
