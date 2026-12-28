"""Counterexamples and acceptance tests on invented data only."""

from math import log, sqrt

import pandas as pd
import pytest

from microalpha.broker import SimulatedBroker
from microalpha.data import MultiCsvDataHandler, StrictDailyPanel
from microalpha.engine import Engine
from microalpha.events import MarketEvent
from microalpha.execution import Executor
from microalpha.portfolio import Portfolio
from microalpha.strategies.flagship_mom import FlagshipMomentumStrategy

JAN = pd.bdate_range(end="2020-01-31", periods=22)
FEB = pd.bdate_range("2020-02-03", periods=3)
DATES = JAN.append(FEB)
MEMBERS = [("2020-01-31", "A"), ("2020-01-31", "B")]


def prices(root, symbol, dates, values):
    frame = pd.DataFrame({"close": values}, index=dates)
    frame.to_csv(root / f"{symbol}.csv")


def inputs(root, members=MEMBERS, today=(30, 40), friday=(110, 90)):
    snapshot = pd.DataFrame(members, columns=["date", "symbol"])
    snapshot["adv_20"] = 10_000_000
    snapshot.to_csv(root / "members.csv", index=False)
    for i, sym in enumerate("AB"):
        prices(root, sym, DATES, [100] * 21 + [friday[i], today[i], 95, 102])


def strategy(root, names=("A", "B"), strict=True, **options):
    return FlagshipMomentumStrategy(
        symbols=names,
        strict_daily=strict,
        universe_path=str(root / "members.csv"),
        lookback_months=1,
        skip_months=0,
        top_frac=0.5,
        bottom_frac=0.0,
        **options,
    )


def simulate(root, names=("A", "B"), strict=True):
    data = (StrictDailyPanel if strict else MultiCsvDataHandler)(root, names)
    model = strategy(root, names, strict)
    portfolio = Portfolio(data)
    Engine(data, model, portfolio, SimulatedBroker(Executor(data))).run()
    return portfolio.trades, portfolio.equity_curve, model.get_filter_diagnostics()


def test_first_arrival_can_reverse_the_legacy_pick(tmp_path):
    inputs(tmp_path)
    forward, reverse = ("A", "B"), ("B", "A")
    # A +10% and B −10% through Friday. Monday's first quote contaminates
    # just one history in the asynchronous path. The first name loses.
    assert simulate(tmp_path, forward, False)[0][0]["symbol"] == "B"
    assert simulate(tmp_path, reverse, False)[0][0]["symbol"] == "A"
    actual = simulate(tmp_path)
    assert actual == simulate(tmp_path, reverse)
    trades, curve, diagnostics = actual
    assert [(t["timestamp"], t["symbol"]) for t in trades] == [(FEB[1].value, "A")]
    assert [row["timestamp"] for row in curve] == [ts.value for ts in DATES]
    decision = diagnostics["per_rebalance"][0]
    assert decision["prices_through"] == JAN[-1].isoformat()
    assert decision["decision_at"] == FEB[0].isoformat()


def test_future_listing_can_insert_an_early_rebalance(tmp_path):
    inputs(tmp_path)
    actual = simulate(tmp_path)
    inputs(tmp_path, MEMBERS + [("2020-02-29", "X")])
    prices(tmp_path, "X", ["2020-02-01"], [900])
    trades, curve, diagnostics = simulate(tmp_path, ("A", "B", "X"), False)
    assert diagnostics["per_rebalance"][0]["decision_at"] == "2020-02-01T00:00:00"
    assert len(curve) == len(DATES) + 1
    # The fabricated Saturday signal fills on a real Monday tick.
    assert trades[0]["timestamp"] == FEB[0].value
    assert simulate(tmp_path) == actual
    with pytest.raises(ValueError, match="calendar mismatch"):
        StrictDailyPanel(tmp_path, ["A", "B", "X"])


def first_decision(root, order=("A", "B"), **changes):
    inputs(root, **changes)
    data = StrictDailyPanel(root, order)
    data.set_date_range(FEB[0], FEB[-1])
    history, last = data.warmup(JAN[0], FEB[0] - pd.Timedelta(days=1))
    assert last == JAN[-1].value
    assert all(len(values) == 22 for values in history.values())
    assert next(data.stream()).timestamp == FEB[0].value
    model = strategy(root, order, warmup_history=history, warmup_through=last)
    # Permute arrivals *after* the handler, independently of its sorted clock.
    signals = []
    for sym in order:
        assert not signals
        price = data.get_latest_price(sym, FEB[0].value)
        signals.extend(model.on_market(MarketEvent(FEB[0].value, sym, price, 0)))
    return signals, model.get_filter_diagnostics()


def test_warm_start_is_identical_under_event_row_and_current_close_mutations(tmp_path):
    expected = first_decision(tmp_path)
    signals, diagnostics = expected
    assert [s.symbol for s in signals] == ["A"]
    assert signals[0].meta["momentum"] == pytest.approx(0.1)
    assert diagnostics["per_rebalance"][0]["prices_through"] == JAN[-1].isoformat()
    assert expected == first_decision(
        tmp_path, ("B", "A"), members=MEMBERS[::-1], today=(1, 500)
    )
    # Moving a prior close instead must change the decision.
    changed, _ = first_decision(tmp_path, friday=(110, 130))
    assert [s.symbol for s in changed] == ["B"]


def test_tied_scores_have_a_deterministic_ticker_break(tmp_path):
    tied = first_decision(tmp_path, friday=(110, 110))
    assert [s.symbol for s in tied[0]] == ["A"]
    assert (
        first_decision(tmp_path, ("B", "A"), members=MEMBERS[::-1], friday=(110, 110))
        == tied
    )


def test_covariance_uses_the_same_ten_completed_returns_per_name(tmp_path):
    inputs(tmp_path, friday=(110, 120))
    panel = StrictDailyPanel(tmp_path, ["A", "B"])
    history, last = panel.warmup(JAN[0], JAN[-1])
    model = FlagshipMomentumStrategy(
        symbols=panel.symbols,
        strict_daily=True,
        universe_path=str(tmp_path / "members.csv"),
        lookback_months=1,
        skip_months=0,
        top_frac=1.0,
        bottom_frac=0.0,
        cov_lookback_days=10,
        warmup_history=history,
        warmup_through=last,
    )
    assert not model.on_market(MarketEvent(FEB[0].value, "B", 11, 0))
    signals = model.on_market(MarketEvent(FEB[0].value, "A", 900, 0))
    weights = {s.symbol: s.meta["weight"] for s in signals}
    # Nine zero log returns and one Friday move give sample variance x²/10.
    # Equal risk contributions for two names imply an inverse volatility ratio.
    a = sqrt(log(1.1) ** 2 / 10 + 1e-8)
    b = sqrt(log(1.2) ** 2 / 10 + 1e-8)
    assert weights == pytest.approx({"A": b / (a + b), "B": a / (a + b)}, abs=1e-5)


def test_midperiod_first_session_does_not_fabricate_a_rebalance(tmp_path):
    inputs(tmp_path)
    panel = StrictDailyPanel(tmp_path, ["A", "B"])
    history, cutoff = panel.warmup(JAN[0], FEB[0])
    model = strategy(tmp_path, warmup_history=history, warmup_through=cutoff)
    panel.set_date_range(FEB[1], FEB[-1])
    for event in panel.stream():
        assert not model.on_market(event)
    assert model.get_filter_diagnostics()["rebalance_count"] == 0


def test_warm_start_cutoff_and_score_maturity(tmp_path):
    inputs(tmp_path)
    panel = StrictDailyPanel(tmp_path, ["A", "B"])
    history, last = panel.warmup(JAN[1], JAN[-1])
    model = strategy(tmp_path, warmup_history=history, warmup_through=last)
    assert len(history["A"]) == 21
    for symbol in panel.symbols:
        assert not model.on_market(MarketEvent(FEB[0].value, symbol, 999, 0))
    # The first current event must not give either name its 22nd bar.
    assert model.get_filter_diagnostics()["per_rebalance"][0]["with_history"] == 0
    with pytest.raises(ValueError, match="aligned warmup"):
        strategy(tmp_path, warmup_history=history)
    with pytest.raises(ValueError, match="aligned warmup"):
        strategy(tmp_path, warmup_history={"A": [1], "B": []}, warmup_through=last)
    overlap, cutoff = panel.warmup(JAN[0], FEB[0])
    model = strategy(tmp_path, warmup_history=overlap, warmup_through=cutoff)
    with pytest.raises(ValueError, match="follow prior"):
        model.on_market(MarketEvent(FEB[0].value, "A", 999, 0))


def test_ineligible_ticker_is_rejected_only_when_snapshot_becomes_usable(tmp_path):
    inputs(tmp_path, MEMBERS + [("2020-02-29", "X")])
    model = strategy(tmp_path)
    for event in StrictDailyPanel(tmp_path, ["A", "B"]).stream():
        model.on_market(event)
    assert set(model.sector_map) == {"A", "B"}
    model.on_market(MarketEvent(pd.Timestamp("2020-03-02").value, "A", 95, 0))
    with pytest.raises(ValueError, match="outside the daily panel"):
        model.on_market(MarketEvent(pd.Timestamp("2020-03-02").value, "B", 95, 0))


def test_engine_requires_the_aligned_exact_panel_for_this_strategy(tmp_path):
    inputs(tmp_path)
    model = strategy(tmp_path)
    for data in (
        MultiCsvDataHandler(tmp_path, ["A", "B"]),
        StrictDailyPanel(tmp_path, ["A"]),
    ):
        with pytest.raises(ValueError, match="matching StrictDailyPanel"):
            Engine(data, model, Portfolio(data), SimulatedBroker(Executor(data)))


@pytest.mark.parametrize(
    "dates, values",
    [
        (["2020-01-01", "2020-01-01"], [1, 2]),
        (["2020-01-02", "2020-01-01"], [1, 2]),
        (["2020-01-01", None], [1, 2]),
        (["2020-01-01 00:01:00"], [1]),
        (["2020-01-01T00:00:00Z"], [1]),
        (["2020-01-01"], [0]),
        (["2020-01-01"], [-1]),
        (["2020-01-01"], [float("nan")]),
        (["2020-01-01"], [float("inf")]),
        (["2020-01-01"], ["bad"]),
        ([], []),
    ],
)
def test_invalid_daily_panel_is_rejected_before_slicing(tmp_path, dates, values):
    prices(tmp_path, "A", dates, values)
    with pytest.raises((TypeError, ValueError)):
        StrictDailyPanel(tmp_path, ["A"])


@pytest.mark.parametrize("names", [[], ["A", " a "], [""], "AB"])
def test_invalid_panel_declaration(tmp_path, names):
    with pytest.raises(ValueError, match="panel"):
        StrictDailyPanel(tmp_path, names)
