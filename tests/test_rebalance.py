"""Trading identities and report checks. No historical returns needed."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from microalpha.market_replay import _paired_indices
from microalpha.rebalance import Terms, account, load_report, timing, trade


@pytest.mark.parametrize(
    "before,target,size,multiple",
    [(0, 0.625, 1e6, 1), (0.9, 0.4, 1e6, 1), (0.5, 1.5, 3.4e6, 5), (1.35, 0, 1e6, 1)],
)
def test_trade_pays_the_fee_and_hits_the_post_fee_weight(
    before, target, size, multiple
):
    change, fee = trade(before, target, size, multiple)
    amount = abs(size * change)
    charge = amount * multiple * (0.85 + 10 * math.sqrt(amount / 20e9)) / 1e4
    stock = size * (before + change)
    money = size * (1 - before - change) - charge
    assert size * fee == pytest.approx(charge, abs=1e-10)
    assert stock + money == pytest.approx(size - charge, abs=1e-8)
    assert stock / (stock + money) == pytest.approx(target, abs=2e-15)


def test_constant_target_requires_turnover_after_a_price_move():
    paths = account(
        np.array([0.2, -0.1, 0.0]),
        np.zeros(3),
        np.full(3, 0.5),
        Terms(start_invested=True),
    )
    # $50 in stock becomes $60 out of $110. Later $50 becomes $45 out of $95.
    assert paths.turnover[0] == 0
    for when, weight in [(1, 60 / 110), (2, 45 / 95)]:
        assert paths.fees[when] > 0
        target = 0.5 * (1 - paths.fees[when])
        assert paths.turnover[when] == pytest.approx(abs(target - weight), abs=1e-15)
    assert paths.returns[1] == pytest.approx((1 - paths.fees[1]) * 0.95 - 1)


def test_monthly_positions_keep_both_holdings_until_the_next_trade():
    path = account(
        np.array([0.2, -0.1, 0.05]),
        np.array([0, 0.01, 0.0]),
        np.full(3, 0.5),
        Terms(start_invested=True),
        trade_on=np.array([True, False, True]),
    )
    assert np.array_equal(path.turnover[:2], [0, 0])
    assert np.array_equal(path.fees[:2], [0, 0])
    # No rebalance means $60 and $50 become $54 and $50.50.
    assert math.prod(path.returns[:2] + 1) == pytest.approx(1.045)
    expected = 54 / 104.5 - 0.5 * (1 - path.fees[2])
    assert path.turnover[2] == pytest.approx(expected)


def test_borrow_only_the_weight_above_one():
    w = np.array([1.5, 0.5])
    path = account(
        np.zeros(2), np.array([0.001, 0.001]), w, Terms(cost_multiple=0, funding_bp=300)
    )
    np.testing.assert_allclose(
        path.returns, [-0.5 * (0.001 + 0.03 / 252), 0.0005], atol=1e-15
    )


def test_capital_affects_impact_only_after_a_gain():
    w = np.array([0.75, 0.25])
    r = np.array([0.2, 0.0])
    a = account(r, np.zeros(2), w, Terms())
    b = account(r, np.zeros(2), w, Terms(varying_size=True))
    assert b.fees[0] == a.fees[0]
    assert b.fees[1] > a.fees[1]


def test_plateau_with_unchanged_holdings_does_not_generate_churn():
    r = np.zeros(3)
    a = account(r, r, np.ones(3), Terms())
    assert a.fees[0] > 0
    assert a.turnover[0] == pytest.approx(1 - a.fees[0])
    np.testing.assert_array_equal(a.turnover[1:], 0)


def test_later_returns_and_weights_do_not_change_an_earlier_trade():
    m = np.array([0.02, 0.04, -0.03, 0.09])
    cash = np.full(4, 0.0001)
    weight = np.array([0.6, 0.3, 1.2, 1.5])
    terms = Terms(varying_size=True, funding_bp=100)
    a = account(m, cash, weight, terms)
    b = account(m[:3], cash[:3], weight[:3], terms)
    c = account(np.r_[m[:2], -0.6, 0.12], cash, np.r_[weight[:3], 0.2], terms)
    np.testing.assert_array_equal(a.returns[:3], b.returns)
    np.testing.assert_array_equal(a.turnover[:3], c.turnover[:3])
    np.testing.assert_array_equal(a.fees[:3], c.fees[:3])


def test_timing_uses_previous_targets_without_moving_the_returns():
    dates = np.array(
        ["2020-12-29", "2020-12-30", "2020-12-31", "2021-01-04", "2021-01-05"]
    )
    m = np.array([0.5, 0.04, -0.03, 0.09, -0.05])
    cash = np.array([0.1, 0.001, 0.002, 0.003, 0.004])
    w = np.array([0.55, 0.7, 1.3, 0.3, 0.65])
    t = timing(dates, m, cash, w, 0.6)
    assert t["sessions"] == 4 and t["dates"] == [dates[1], dates[-1]]
    assert t["fresh_start"]["from"] == "2021-01-04"
    assert t["fresh_start"]["sessions"] == 2
    assert t["fresh_start"]["delayed"] == account(
        m[3:], cash[3:], w[2:-1], Terms()
    ).summary(cash[3:])
    assert t["opening_year"]["mean_weight"] == pytest.approx(1.0)
    assert t["opening_year"]["sessions_over_one"] == 1
    assert t["fresh_start"]["no_borrowing"] == account(
        m[3:], cash[3:], np.minimum(1.0, w[3:]), Terms()
    ).summary(cash[3:])
    periods = t["period_returns"]
    assert [p["sessions"] for p in periods.values()] == [2, 2]
    for title, weights in [
        ("daily", w[1:]),
        ("delayed", w[:-1]),
        ("fixed", np.full(4, 0.6)),
    ]:
        path = account(m[1:], cash[1:], weights, Terms())
        assert t[title] == path.summary(cash[1:])
        assert math.prod(1 + p[title] for p in periods.values()) == pytest.approx(
            math.prod(1 + path.returns), abs=1e-14
        )
    assert t["delayed"]["compound_return"] != t["daily"]["compound_return"]


def test_block_indices_preserve_the_seed_and_wrap_at_the_end():
    # Reconstruct one batch using a running index instead of a vectorized origin.
    n = 19
    indices = next(_paired_indices(n, 5))
    rng = np.random.default_rng([20260715, 5])
    restart = rng.random((32, n)) < 0.2
    origins = rng.integers(n, size=(32, n))
    expected = origins.copy()
    for j in range(1, n):
        for i in range(32):
            if not restart[i, j]:
                expected[i, j] = (expected[i, j - 1] + 1) % n
    np.testing.assert_array_equal(indices, expected)


def test_mismatched_receipt_stops_before_opening_the_ledger(tmp_path):
    (tmp_path / "receipt.json").write_text("{}")
    with pytest.raises(ValueError, match="receipt.json does not match"):
        load_report(tmp_path)


def test_published_receipt_authenticates_the_metrics_before_the_ledger(tmp_path):
    source = (
        Path(__file__).resolve().parents[1] / "docs/assets/market_case/receipt.json"
    )
    receipt = tmp_path / "receipt.json"
    receipt.write_bytes(source.read_bytes())
    (tmp_path / "metrics.json").write_text("{}")
    with pytest.raises(ValueError, match="metrics.json does not match"):
        load_report(tmp_path)

    receipt.write_bytes(source.read_bytes() + b" ")
    with pytest.raises(ValueError, match="receipt.json does not match"):
        load_report(tmp_path)


def test_cash_alignment_and_solvency_are_required():
    with pytest.raises(ValueError, match="equal nonempty"):
        account(np.zeros(3), np.zeros(2), np.ones(3), Terms())
    with pytest.raises(ArithmeticError, match="account balance"):
        account(np.array([-0.8]), np.zeros(1), np.array([1.5]), Terms())
    a = account(np.array([0.1, 0.01]), np.zeros(2), np.ones(2), Terms())
    with pytest.raises(ValueError, match="same dates"):
        a.summary(np.zeros(1))
    assert a.summary(np.array([0.02, 0.02]))["drawdown"] == 0.0
