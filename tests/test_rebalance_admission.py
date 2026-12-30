"""End-to-end counterexamples on invented prices and precisely scheduled fills."""

from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
import pytest

from microalpha.broker import SimulatedBroker
from microalpha.capital import VolatilityScaledPolicy
from microalpha.data import StrictDailyPanel
from microalpha.engine import Engine
from microalpha.execution import TWAP
from microalpha.market_metadata import SymbolMeta
from microalpha.portfolio import Portfolio
from microalpha.strategies.flagship_mom import FlagshipMomentumStrategy

# One prior 1/64 return, then zero. Three prices give sigma 1/128.
CASH = 13_000
TARGET = CASH / 128
JAN = pd.bdate_range(end="2020-01-31", periods=22)
FEB = pd.bdate_range("2020-02-03", periods=3)
MAR = pd.bdate_range("2020-03-02", periods=3)
APR = pd.bdate_range("2020-04-01", periods=3)


def run(
    names="A",
    *,
    end=FEB[-1],
    budget=1.0,
    top=1.0,
    bottom=0.0,
    limits=None,
    sizing=True,
    frequency="M",
    snapshot=None,
    sector=2,
    changes=None,
    execution=None,
):
    dates = JAN.append(pd.bdate_range("2020-02-03", end))
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        for i, s in enumerate(names):
            px = pd.Series(130.0, index=dates, name="close")
            px.iloc[:21] = 128
            px.iloc[0] = 127 + i
            for (sym, date), price in (changes or {}).items():
                if s == sym:
                    px.loc[date] = price
            px.to_csv(folder / f"{s}.csv")
        if snapshot is None:
            snapshot = [(JAN[-1], s, 8_000_000) for s in names]
        universe = pd.DataFrame(snapshot, columns=["date", "symbol", "adv_20"])
        universe["sector"] = "ONE"
        universe.to_csv(folder / "universe.csv", index=False)
        data = StrictDailyPanel(folder, list(names))
        model = FlagshipMomentumStrategy(
            list(names),
            str(folder / "universe.csv"),
            strict_daily=True,
            lookback_months=1,
            skip_months=0,
            top_frac=top,
            bottom_frac=bottom,
            min_adv=1,
            max_positions_per_sector=sector,
            total_risk_budget=budget,
            cov_lookback_days=10,
            rebalance_frequency=frequency,
        )
        policy = (
            VolatilityScaledPolicy(lookback=3, target_dollar_vol=TARGET)
            if sizing
            else None
        )
        account = Portfolio(
            data, initial_cash=CASH, capital_policy=policy, **(limits or {})
        )
        options = dict(execution or {})
        broker = SimulatedBroker(TWAP(data, slices=2, **options))
        Engine(data, model, account, broker).run()
        return model, account


def holdings(account):
    return {s: row.qty for s, row in account.positions.items() if row.qty}


@pytest.mark.parametrize("budget,qty", [(0.1, 10), (0.4, 40)])
def test_vol_policy_cannot_increase_the_allocation(budget, qty):
    _, p = run(budget=budget, limits={"max_portfolio_heat": 0.5})
    assert holdings(p) == {"A": qty}


@pytest.mark.parametrize(
    "limit",
    ["max_gross_leverage", "max_portfolio_heat", "max_exposure", "turnover_cap"],
)
def test_joint_limit_on_two_individually_admissible_orders(limit):
    value = 0.75 * CASH if limit == "turnover_cap" else 0.75
    _, p = run("AB", limits={limit: value}, sizing=False)
    # Integer shares rounded down after scaling, independent of insertion order.
    assert holdings(p) == {"A": 37, "B": 37}
    assert p.total_turnover <= 0.75 * CASH


def test_sector_slots_are_shared_by_sibling_orders():
    _, p = run("AB", limits={"max_positions_per_sector": 1})
    assert holdings(p) == {"A": 50}


def test_no_position_can_be_left_in_a_fully_ineligible_universe():
    _, p = run(
        end=MAR[-1],
        sizing=False,
        snapshot=[("2020-01-31", "A", 10), ("2020-02-29", "A", 0)],
    )
    assert not holdings(p)
    assert len(p.trades) == 4


def test_later_entry_is_not_suppressed_by_a_zero_quantity():
    _, p = run(end=MAR[-1], sizing=False, changes={("A", FEB[0]): 14000.0})
    assert holdings(p) == {"A": 100}
    assert p.trades[0]["timestamp"] == MAR[1].value


def test_retry_remaining_inventory_after_a_partial_exit():
    # Each slice fills half the request, rounded down. The original exit
    # leaves 26 shares, so next month we expect two further sales of six.
    half = dict(
        limit_mode="IOC",
        queue_randomize=False,
        queue_coefficient=0.025,
        symbol_meta={s: SymbolMeta(spread_bps=10, volatility_bps=10) for s in "AB"},
    )
    _, p = run(
        "AB",
        end=APR[-1],
        sizing=False,
        snapshot=[("2020-01-31", "A", 1000), ("2020-02-29", "B", 1000)],
        execution=half,
    )
    assert holdings(p) == {"A": 14, "B": 74}
    assert [t["qty"] for t in p.trades if t["symbol"] == "A"] == [
        25,
        25,
        -12,
        -12,
        -6,
        -6,
    ]


@pytest.mark.parametrize("end", ["2020-02-04", "2020-02-07"])
def test_no_fresh_decision_while_slices_are_pending(end):
    # The February 4 decision collides with the second pending slice
    # even if our input ends on February 4.
    with pytest.raises(ValueError, match="pending"):
        run(
            "AB",
            end=pd.Timestamp(end),
            sizing=False,
            snapshot=[("2020-01-31", "A", 1000), ("2020-02-03", "B", 1000)],
            frequency="D",
        )


def test_drawdown_halt_blocks_the_second_purchase():
    _, p = run(
        sizing=False, limits={"max_drawdown_stop": 0.30}, changes={("A", FEB[-1]): 26}
    )
    assert p.drawdown_halted
    assert holdings(p) == {"A": 50}
    assert p.equity_curve[-1]["equity"] == 7800


def test_zero_weight_budget_creates_no_entries():
    _, account = run("AB", budget=0)
    assert not account.trades and not holdings(account)


def test_every_subset_of_pending_orders_respects_pretrade_caps():
    """The extreme net, gross and turnover occur at corners of the fill box."""
    from itertools import product
    from random import Random

    from microalpha.daily_orders import _reserve

    rng = Random(37193)
    names = "ABCDE"
    for _ in range(500):
        q = {s: rng.randint(-20, 20) for s in names}
        target = {s: rng.randint(-40, 40) for s in names}
        prices = {s: rng.randint(1, 140) for s in names}
        current = [q[s] * prices[s] for s in names]
        caps = dict(
            net_limit=abs(sum(current)) + rng.randint(0, 900),
            gross_limit=sum(map(abs, current)) + rng.randint(0, 1500),
            turnover_left=rng.randint(0, 9200),
        )
        orders = _reserve(q, target, prices, **caps)
        assert _reserve(dict(reversed(q.items())), target, prices, **caps) == orders
        for s in names:
            assert min(q[s], target[s]) <= q[s] + orders[s] <= max(q[s], target[s])
        assert sum(abs(orders[s]) * prices[s] for s in names) <= caps["turnover_left"]
        for flags in product((0, 1), repeat=len(names)):
            v = [(q[s] + flag * orders[s]) * prices[s] for s, flag in zip(names, flags)]
            assert abs(sum(v)) <= caps["net_limit"]
            assert sum(map(abs, v)) <= caps["gross_limit"]


def test_removed_membership_cannot_release_a_sector_slot_before_fill():
    half = dict(
        limit_mode="IOC",
        queue_randomize=False,
        queue_coefficient=0.025,
        symbol_meta={s: SymbolMeta(spread_bps=10, volatility_bps=10) for s in "AB"},
    )
    model, p = run(
        "AB",
        end=MAR[-1],
        sizing=False,
        execution=half,
        limits={"max_positions_per_sector": 1},
        snapshot=[("2020-01-31", "A", 1000), ("2020-02-29", "B", 1000)],
    )
    assert model.sector_map == {"B": "ONE"}
    assert holdings(p) == {"A": 26}
    assert p.sector_of["A"] == "ONE"


def test_equal_scores_cannot_collapse_both_sleeves_into_one_buy():
    model, p = run(
        "AB", top=0.5, bottom=0.5, sizing=False, changes={("B", JAN[0]): 127}
    )
    slots = model.get_filter_diagnostics()["per_rebalance"][-1]
    assert (slots["long_selected"], slots["short_selected"]) == (1, 1)
    assert holdings(p) == {"A": 50, "B": -50}


def test_overlapping_target_sleeves_cannot_silently_drop_shorts():
    with pytest.raises(ValueError, match="overlap"):
        run("AB", top=1, bottom=0.5, sizing=False)
