"""Timing and size controls on the fixed daily example."""

from __future__ import annotations

import pandas as pd
import pytest

from microalpha.data import StrictDailyPanel
from microalpha.events import FillEvent, MarketEvent
from microalpha.market_metadata import SymbolMeta
from microalpha.portfolio import Portfolio


def same_prices(root, symbols=("A", "Z")):
    dates = pd.DatetimeIndex(["2020-01-03", "2020-01-06", "2020-01-07"])
    for symbol in symbols:
        pd.DataFrame({"close": [10, 11, 9]}, index=dates).to_csv(root / f"{symbol}.csv")
    return StrictDailyPanel(root, symbols), [d.value for d in dates]


@pytest.mark.parametrize("short", ["A", "Z"])
def test_short_accrues_once_per_session_on_opening_inventory(tmp_path, short):
    # Same Friday short. Its financing cannot depend on the ticker spelling
    # or another instrument printing after this fill.
    data, dates = same_prices(tmp_path)
    portfolio = Portfolio(
        data_handler=data,
        symbol_meta={short: SymbolMeta(borrow_fee_annual_bps=2520)},
    )
    for tick in data.stream():
        portfolio.on_market(tick)
        if tick.timestamp == dates[0] and tick.symbol == short:
            portfolio.on_fill(FillEvent(tick.timestamp, short, -100, 10, 0, 0))
        elif tick.timestamp == dates[1] and tick.symbol == short:
            portfolio.on_fill(FillEvent(tick.timestamp, short, 50, 11, 0, 0))
        expected = {dates[0]: 0, dates[1]: 1.1, dates[2]: 1.1 + 0.45}
        portfolio.refresh_equity_after_fills(tick.timestamp)
        assert portfolio.borrow_cost_total == pytest.approx(expected[tick.timestamp])


def test_weekend_does_not_add_trading_sessions(tmp_path):
    data, dates = same_prices(tmp_path)
    p = Portfolio(data, symbol_meta={"A": SymbolMeta(borrow_fee_annual_bps=2520)})
    # The existing short is carried into Friday. Charge once on Friday and
    # once on Monday, regardless of how many events share those sessions.
    p.on_fill(FillEvent(dates[0] - 1, "A", -100, 10, 0, 0))
    for i in (0, 1):
        p.on_market(MarketEvent(dates[i], "A", 10 + i, 0))
        p.on_market(MarketEvent(dates[i], "Z", 10 + i, 0))
    assert p.borrow_cost_total == pytest.approx(1.0 + 1.1)


def test_explicit_zero_borrow_does_not_use_default(tmp_path):
    data, dates = same_prices(tmp_path)
    p = Portfolio(
        data,
        symbol_meta={"A": SymbolMeta(borrow_fee_annual_bps=0)},
        borrow_cfg={"annual_fee_bps": 2520},
    )
    p.on_fill(FillEvent(dates[0] - 1, "A", -100, 10, 0, 0))
    p.on_market(MarketEvent(dates[0], "A", 10, 0))
    assert p.borrow_cost_total == 0
