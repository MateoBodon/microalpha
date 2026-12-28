"""Synthetic calendar and sector controls for dated, complete universe files."""

import pandas as pd
import pytest

from microalpha.data import MultiCsvDataHandler
from microalpha.engine import Engine
from microalpha.events import MarketEvent, SignalEvent
from microalpha.portfolio import Portfolio, PortfolioPosition
from microalpha.strategies.flagship_mom import FlagshipMomentumStrategy

JAN = [("2020-01-31", "AAA", "A", 500), ("2020-01-31", "BBB", "A", 400)]
FUTURE = [("2020-02-29", "AAA", "B", 500), ("2020-02-29", "BBB", "C", 400)]
CHANGED = [("2020-02-29", "AAA", "X", 0), ("2020-02-29", "CCC", "Y", 300)]


def strategy(tmp_path, rows, frequency="M"):
    path = tmp_path / "snapshot.csv"
    frame = pd.DataFrame(rows, columns=["date", "symbol", "sector", "adv_20"])
    frame["close"] = 100
    frame.to_csv(path, index=False)
    history = {
        "AAA": [100 + i for i in range(28)],
        "BBB": [100 - i for i in range(28)],
        "CCC": [100 + 0.5 * i for i in range(28)],
    }
    return FlagshipMomentumStrategy(
        symbols=history,
        universe_path=str(path),
        lookback_months=1,
        skip_months=0,
        min_adv=100,
        top_frac=1.0,
        bottom_frac=0.0,
        warmup_history=history,
        rebalance_frequency=frequency,
    )


def event(date, symbol="AAA"):
    return MarketEvent(pd.Timestamp(date).value, symbol, 130.0, 1000)


def test_future_mutation_cannot_change_existing_decision(tmp_path):
    runs = [strategy(tmp_path, rows) for rows in (JAN, JAN + FUTURE, JAN + CHANGED)]
    earlier = []
    for model in runs:
        assert not model.on_market(event("2020-01-31"))
        signals = model.on_market(event("2020-02-03"))
        earlier.append(
            (signals, model.get_filter_diagnostics(), dict(model.sector_map))
        )
    assert {s.symbol for s in earlier[0][0]} == {"AAA", "BBB"}
    assert earlier[0] == earlier[1] == earlier[2]
    report = earlier[0][1]["per_rebalance"][0]
    assert report["period_end"] == "2020-02-29"
    assert report["decision_at"] == "2020-02-03T00:00:00"
    assert report["snapshot_date"] == "2020-01-31"
    # Positive control. Replacing the February membership and ADV matters in March.
    assert not runs[1].on_market(event("2020-03-02"))
    changed = runs[2].on_market(event("2020-03-02"))
    assert {(s.symbol, s.side) for s in changed} == {
        ("AAA", "EXIT"),
        ("BBB", "EXIT"),
        ("CCC", "LONG"),
    }


def test_future_ticker_cannot_start_rebalance_before_eligible_price(tmp_path):
    current = [("2020-01-31", "BBB", "B", 300), ("2020-01-31", "CCC", "C", 300)]
    for name in ("AAA", "BBB", "CCC"):
        frame = pd.DataFrame(
            {"close": [110, 150]}, index=pd.to_datetime(["2020-01-31", "2020-02-03"])
        )
        frame.to_csv(tmp_path / f"{name}.csv")

    def simulate(rows):
        # The runner takes the symbol union, including later listings.
        names = sorted({row[1] for row in rows})
        model = strategy(tmp_path, rows)
        prices = MultiCsvDataHandler(tmp_path, names)
        return [s for tick in prices.stream() for s in model.on_market(tick)]

    baseline = simulate(current)
    assert {s.symbol for s in baseline} == {"BBB", "CCC"}
    assert simulate(current + [("2020-02-29", "AAA", "A", 100)]) == baseline


def test_no_eligible_file_is_an_empty_rebalance(tmp_path):
    model = strategy(tmp_path, FUTURE)
    model.on_market(event("2020-01-31"))
    assert model.on_market(event("2020-02-03")) == []
    assert model.get_filter_diagnostics()["per_rebalance"][0]["universe_total"] == 0
    assert not model.sector_map


def test_actual_date_and_closed_day_rule_across_multiple_daily_snapshots(tmp_path):
    rows = [("2020-01-16", "BBB", "B", 200), ("2020-01-15", "AAA", "A", 200)]
    model = strategy(tmp_path, rows, "D")
    model.on_market(event("2020-01-14"))
    assert not model.on_market(event("2020-01-15 23:59:59.999999999"))
    assert [s.symbol for s in model.on_market(event("2020-01-16"))] == ["AAA"]
    signals = model.on_market(event("2020-01-17", "BBB"))
    assert {s.symbol for s in signals} == {"AAA", "BBB"}
    assert model.sector_map == {"BBB": "B"}


def test_portfolio_cap_uses_current_sector_and_preserves_config(tmp_path):
    model = strategy(tmp_path, JAN + FUTURE + [("2020-03-31", "BBB", "D", 500)])
    assert model.sector_map == {}
    config = {"AAA": "STATIC", "OTHER": "FIXED"}

    class Prices:
        def get_latest_price(self, symbol, timestamp):
            return 100.0

    class Observe(Portfolio):
        def on_signal(self, signal):
            if signal.symbol == "BBB":
                self.bbb_size = self._sized_quantity(signal)
                self.bbb_reason = self._last_sizing_reject_reason
            return []

    portfolio = Observe(Prices(), sectors=config, max_positions_per_sector=1)
    portfolio.positions["AAA"] = PortfolioPosition(qty=1)
    engine = Engine(Prices(), model, portfolio, None)
    engine._on_market(event("2020-01-31"))
    engine._on_market(event("2020-02-03"))
    assert portfolio.bbb_size == 0
    assert portfolio.bbb_reason == "max_positions_per_sector"
    assert portfolio.sector_of["AAA"] == portfolio.sector_of["BBB"] == "A"
    engine._on_market(event("2020-03-02"))  # No new entries, sectors still change.
    assert portfolio.sector_of["AAA"] == "B"
    assert portfolio.sector_of["BBB"] == "C"
    signal = SignalEvent(portfolio.current_time, "BBB", "LONG", {"weight": 0.5})
    assert portfolio._sized_quantity(signal) > 0
    engine._on_market(event("2020-04-01", "BBB"))
    assert model.sector_map == {"BBB": "D"}
    assert dict(portfolio.sector_of) == {**config, "BBB": "D"}
    assert config == {"AAA": "STATIC", "OTHER": "FIXED"}


@pytest.mark.parametrize("extra", [("", "AAA"), ("2020-01-31", "aaa")])
def test_reject_missing_date_or_ambiguous_snapshot(tmp_path, extra):
    with pytest.raises(ValueError):
        strategy(tmp_path, JAN + [(*extra, "B", 100)])
