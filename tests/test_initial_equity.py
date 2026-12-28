"""Synthetic regressions for metrics measured from an explicit opening balance."""

from __future__ import annotations

import math
from statistics import fmean, pstdev

import pytest

from microalpha.metrics import compute_metrics


def _marks(*values: float, start: int = 1) -> list[dict[str, float | int]]:
    return [{"timestamp": t, "equity": value} for t, value in enumerate(values, start)]


def test_first_close_and_recovery_enter_every_statistic() -> None:
    records = _marks(96, 90, 100, 110)
    result = compute_metrics(
        records, 40, periods=4, initial_equity=100, rf=0.04, hac_lags=1
    )
    returns = [-0.04, -1 / 16, 1 / 9, 0.1]
    frame = result["equity_df"]
    assert frame["timestamp"].tolist() == [1, 2, 3, 4]
    assert frame["returns"].tolist() == pytest.approx(returns)
    assert records == _marks(96, 90, 100, 110)
    assert result["final_equity"] == 110
    assert result["max_drawdown"] == pytest.approx(0.1)
    assert result["max_drawdown_duration"] == 2
    assert result["cagr"] == pytest.approx(0.1)
    assert result["calmar_ratio"] == pytest.approx(1)
    assert result["turnover_per_day"] == 10

    mean, sd = fmean(returns), pstdev(returns)
    assert result["ann_vol"] == pytest.approx(2 * sd)
    assert result["sharpe_ratio"] == pytest.approx(2 * (mean - 0.01) / sd)
    # One Newey-West lag has weight 1/2, applied to both off-diagonals.
    adjacent = sum((x - mean) * (y - mean) for x, y in zip(returns, returns[1:]))
    assert result["sharpe_ratio_se"] == pytest.approx(
        math.sqrt(sd**2 + adjacent / 4) / sd
    )
    downside = math.sqrt((0.04**2 + (1 / 16) ** 2) / 2)
    assert result["sortino_ratio"] == pytest.approx(2 * mean / downside)


def test_fee_only_loss_is_counted_once_and_flat_fill_day_still_counts() -> None:
    # A fee of one at the first fill has already reduced the recorded equity.
    trades = [
        dict(timestamp=1, qty=2, price=20, commission=1, realized_pnl=0),
        dict(timestamp=2, qty=-1, price=22, commission=0, realized_pnl=2),
        dict(timestamp=2, qty=-1, price=18, commission=0, realized_pnl=-2),
    ]
    result = compute_metrics(
        _marks(999, 999, 1000, 995), 80, periods=4, initial_equity=1000, trades=trades
    )
    assert result["equity_df"]["returns"].iloc[0] == pytest.approx(-0.001)
    assert result["max_drawdown_duration"] == 2
    assert result["max_drawdown"] == pytest.approx(0.005)
    assert result["traded_days"] == 2
    assert result["num_trades"] == 3
    assert result["avg_trade_notional"] == pytest.approx(80 / 3)
    assert result["total_realized_pnl"] == 0
    assert result["win_rate"] == 0.5
    assert (
        compute_metrics(_marks(101), 0, initial_equity=100, trades=[])["traded_days"]
        == 0
    )


def test_one_mark_and_constant_returns_have_no_estimated_sharpe() -> None:
    loss = compute_metrics(_marks(98), 0, periods=2, initial_equity=100)
    assert loss["equity_df"]["returns"].tolist() == [-0.02]
    assert loss["max_drawdown_duration"] == 1
    assert loss["max_drawdown"] == pytest.approx(0.02)
    assert loss["cagr"] == pytest.approx(0.98**2 - 1)
    assert loss["sharpe_ratio"] == loss["ann_vol"] == 0
    assert loss["calmar_ratio"] == pytest.approx(-1.98)
    same = compute_metrics(_marks(1100, 1210, 1331), 0, periods=3, initial_equity=1000)
    assert same["cagr"] == pytest.approx(0.331)
    assert same["sharpe_ratio"] == same["sharpe_ratio_se"] == same["ann_vol"] == 0
    assert same["sortino_ratio"] == same["calmar_ratio"] == 0


def test_last_bit_price_rounding_cannot_create_extreme_ratios() -> None:
    rounded = compute_metrics(
        _marks(110, 121, 133.1),
        0,
        periods=3,
        initial_equity=100,
        benchmark_equity=_marks(1000, 1100, 1210, 1331, start=0),
    )
    assert rounded["equity_df"]["returns"].tolist() == pytest.approx([0.1] * 3)
    assert rounded["sharpe_ratio"] == rounded["information_ratio"] == 0
    # Dispersion well above price-rounding noise must remain measurable.
    live = compute_metrics(
        _marks(110, 121, 133.100001), 0, periods=3, initial_equity=100
    )
    assert live["sharpe_ratio"] > 0


@pytest.mark.parametrize("prior", [False, True])
def test_pair_only_intervals_with_real_benchmark_endpoints(prior: bool) -> None:
    benchmark = _marks(80, 100, 100, 90, start=0) if prior else _marks(100, 100, 90)
    result = compute_metrics(
        _marks(110, 99, 108.9),
        0,
        periods=4,
        initial_equity=100,
        benchmark_equity=benchmark,
    )
    x = [0.25, 0, -0.1] if prior else [0, -0.1]
    y = [0.1, -0.1, 0.1] if prior else [-0.1, 0.1]
    cross = sum((a - fmean(x)) * (b - fmean(y)) for a, b in zip(x, y))
    beta = cross / sum((a - fmean(x)) ** 2 for a in x)
    active = [b - a for a, b in zip(x, y)]
    assert result["beta"] == pytest.approx(beta)
    assert result["alpha"] == pytest.approx(4 * (fmean(y) - beta * fmean(x)))
    assert result["information_ratio"] == pytest.approx(
        2 * fmean(active) / pstdev(active)
    )
    assert result["equity_df"]["returns"].tolist() == pytest.approx([0.1, -0.1, 0.1])


def test_flat_benchmark_allows_tracking_error_but_no_beta() -> None:
    flat = compute_metrics(
        _marks(100, 90),
        0,
        initial_equity=100,
        benchmark_equity=_marks(5, 5, 5, start=0),
        periods=4,
    )
    assert flat["alpha"] == flat["beta"] == 0
    assert flat["information_ratio"] == pytest.approx(-2)
    short = compute_metrics(
        _marks(100), 0, initial_equity=100, benchmark_equity=_marks(5)
    )
    assert short["alpha"] == short["beta"] == short["information_ratio"] == 0


@pytest.mark.parametrize("bad", [0, -1.0, math.nan, math.inf, -math.inf, True])
def test_reject_bad_opening_or_any_bad_mark(bad: float) -> None:
    with pytest.raises(ValueError, match="initial_equity"):
        compute_metrics(_marks(100), 0, initial_equity=bad)
    with pytest.raises(ValueError, match="portfolio"):
        compute_metrics(_marks(100, bad, 101), 0, initial_equity=100)
    with pytest.raises(ValueError, match="benchmark"):
        compute_metrics(
            _marks(100), 0, initial_equity=100, benchmark_equity=_marks(bad)
        )


def test_require_real_ordered_marks_and_identical_benchmark_dates() -> None:
    base = 1_700_000_000_000_000_000
    pair = _marks(100, 99, start=base)
    for bad in ([], pair[::-1], pair[:1] * 2, [{"timestamp": math.inf, "equity": 100}]):
        with pytest.raises(ValueError, match="portfolio"):
            compute_metrics(bad, 0, initial_equity=100)
    for other in (
        [],
        pair[::-1],
        pair[:1],
        pair[:1] * 2,
        _marks(100, 99, start=base + 1),
    ):
        with pytest.raises(ValueError, match="benchmark"):
            compute_metrics(pair, 0, initial_equity=100, benchmark_equity=other)
    with pytest.raises(ValueError, match="trade"):
        compute_metrics(
            pair,
            0,
            initial_equity=100,
            trades=[dict(qty=1, price=2, timestamp=base + 2)],
        )


@pytest.mark.parametrize("opening", [1e-300, 1e300])
def test_return_math_at_extreme_scales(opening: float) -> None:
    result = compute_metrics(
        _marks(opening / 2, opening * 1.25), 0, periods=4, initial_equity=opening
    )
    assert result["equity_df"]["returns"].tolist() == pytest.approx([-0.5, 1.5])
    assert result["max_drawdown"] == pytest.approx(0.5)
    assert result["cagr"] == pytest.approx(1.25**2 - 1)
    close = math.nextafter(opening, 0)
    tiny = compute_metrics(_marks(close), 0, periods=1, initial_equity=opening)
    assert tiny["cagr"] == pytest.approx((close - opening) / opening, rel=1e-14, abs=0)


def test_fail_explicitly_on_unrepresentable_returns_or_annual_growth() -> None:
    for start, end in [(1e-300, 1e300), (1e300, 1e-300), (1, 1000)]:
        with pytest.raises(ValueError, match="range"):
            compute_metrics(_marks(end), 0, initial_equity=start)
    with pytest.raises(ValueError, match="Calmar"):
        compute_metrics(_marks(1 - 1e-10, 250), 0, initial_equity=1)
    with pytest.raises(ValueError, match="rf"):
        compute_metrics(_marks(99, 100), 0, initial_equity=100, rf=1e308)


def test_unset_preserves_legacy_curve_and_opening_must_be_a_keyword() -> None:
    old = compute_metrics(_marks(100, 90)[::-1] + _marks(77), 0, 2, None, None, 0, 1)
    assert old["equity_df"]["returns"].tolist() == pytest.approx([0, -0.1])
    assert old["cagr"] == pytest.approx(-0.1)
    assert compute_metrics([], 0)["final_equity"] == 0
    with pytest.raises(TypeError):
        compute_metrics(_marks(99), 0, 2, None, None, 0, 1, 100)
