"""A shorter tape must leave orders unfinished without changing earlier fills."""

import pandas as pd
import pytest

from microalpha.broker import SimulatedBroker
from microalpha.data import MultiCsvDataHandler
from microalpha.engine import Engine
from microalpha.events import OrderEvent, SignalEvent
from microalpha.execution import TWAP, VWAP, Executor, ImplementationShortfall
from microalpha.market_metadata import SymbolMeta
from microalpha.order_flow import OrderFlowDiagnostics
from microalpha.portfolio import Portfolio

DAYS = pd.date_range("2025-02-03", periods=5)


def _data(folder, rows, mode):
    # B keeps the exchange open even when A stops reporting.
    for symbol, dates in (("A", rows), ("B", range(5))):
        pd.DataFrame(
            {"close": [100 + d for d in dates]}, index=DAYS[list(dates)]
        ).to_csv(folder / f"{symbol}.csv")
    return MultiCsvDataHandler(folder, ["B", "A"], mode=mode)


def _replay(data, executor, qty, side="LONG"):
    flow = OrderFlowDiagnostics()
    fills = []
    seen = []

    class Account(Portfolio):
        def on_fill(self, fill):
            fills.append((fill.timestamp, fill.qty, fill.price, fill.commission))
            super().on_fill(fill)

    account = Account(data, initial_cash=10000, order_flow=flow)

    class Trade:
        def on_market(self, event):
            if event.symbol != "A":
                return []
            held = account.positions.get("A")
            seen.append((event.timestamp, account.cash, held.qty if held else 0))
            if len(seen) == 1:
                return [SignalEvent(event.timestamp, "A", side, meta={"qty": qty})]
            return []

    engine = Engine(data, Trade(), account, SimulatedBroker(executor))
    engine.run()
    return fills, seen, flow.payload(), account, engine


@pytest.mark.parametrize("mode", ["exact", "ffill"])
@pytest.mark.parametrize(
    "model,options,qty,sizes",
    [
        (TWAP, {}, 11, [3, 3, 3, 2]),
        (VWAP, {}, 11, [3, 3, 3, 2]),
        (ImplementationShortfall, {"urgency": 0.5}, 15, [8, 4, 2, 1]),
    ],
)
def test_later_quotes_cannot_resize_earlier_fills(
    tmp_path, mode, model, options, qty, sizes
):
    prefix = None
    for rows in (3, 5, 2, 1):
        data = _data(tmp_path, range(rows), mode)
        executor = model(data, slices=4, commission=0.25, **options)
        fills, seen, payload, account, engine = _replay(data, executor, qty)
        expected = sizes[: rows - 1]
        assert fills == [
            (DAYS[k].value, n, 100 + k, n * 0.25) for k, n in enumerate(expected, 1)
        ]
        if prefix is None:
            prefix = seen[:rows]
        assert seen[: min(3, rows)] == prefix[:rows]
        assert account.cash == 10000 - sum(n * (p + 0.25) for _, n, p, _ in fills)
        assert (account.positions["A"].qty if fills else 0) == sum(expected)
        missing = qty - sum(expected)
        residual = {"end_of_data": missing} if missing else {}
        assert engine.unfilled_qty_by_reason == residual
        assert len(payload["entries"]) == 1
        entry = payload["entries"][0]
        assert entry["rebalance_date"] == "2025-02-03"
        assert entry["orders_accepted_count"] == 1
        assert entry["orders_rejected_count"] == 0
        for row in (entry, payload["summary"]):
            assert row["quote_orders"] == 1
            assert row["quote_accepted_qty"] == qty
            assert row["quote_filled_qty"] == sum(expected)
            assert row["quote_unfilled_qty_by_reason"] == residual


def test_no_calendar_request_or_fill_on_a_carried_price(tmp_path):
    data = _data(tmp_path, [0, 2, 4], "ffill")

    def forbidden(*args, **kwargs):
        raise AssertionError("the simulator requested a future calendar")

    data.get_future_timestamps = forbidden
    for model in (Executor, TWAP, VWAP, ImplementationShortfall):
        kwargs = {} if model is Executor else {"slices": 2}
        if model is ImplementationShortfall:
            kwargs["urgency"] = 1.0
        fills, _, _, _, _ = _replay(data, model(data, **kwargs), 20, "SHORT")
        expected = [(2, -20)] if model is Executor else [(2, -10), (4, -10)]
        assert [(t, n) for t, n, _, _ in fills] == [
            (DAYS[k].value, n) for k, n in expected
        ]


@pytest.mark.parametrize("model", [TWAP, VWAP, ImplementationShortfall])
def test_one_share_finishes_on_the_first_available_quote(tmp_path, model):
    data = _data(tmp_path, range(5), "exact")
    executor = model(data, slices=4)
    order = OrderEvent(DAYS[0].value, "A", 1, "BUY")
    plans = executor.plan(order, order.timestamp)
    assert [(x.timestamp, x.qty) for x in plans] == [(DAYS[1].value, 1)]
    aggregate = executor.execute(order, order.timestamp)
    assert (aggregate.timestamp, aggregate.qty) == (DAYS[1].value, 1)


def test_ioc_remainder_and_window_end_are_different(tmp_path):
    data = _data(tmp_path, range(3), "ffill")
    executor = TWAP(
        data,
        slices=4,
        commission=0.25,
        limit_mode="IOC",
        queue_randomize=False,
        queue_coefficient=0.025,
        symbol_meta={"A": SymbolMeta(spread_bps=10, volatility_bps=10)},
    )
    fills, _, payload, account, _ = _replay(data, executor, 80)
    assert [n for _, n, _, _ in fills] == [10, 10]
    assert account.cash == 10000 - 10 * (101 + 102) - 5
    for row in (*payload["entries"], payload["summary"]):
        assert row["quote_filled_qty"] == 20
        assert row["quote_unfilled_qty_by_reason"] == {
            "partial_fill": 20,
            "end_of_data": 40,
        }


@pytest.mark.parametrize("model", [TWAP, VWAP, ImplementationShortfall])
def test_dated_plan_leaves_missing_slices_unfilled(tmp_path, model):
    data = _data(tmp_path, range(3), "ffill")
    executor = model(data, slices=4)
    order = OrderEvent(DAYS[0].value, "A", 80, "BUY")
    plans = executor.plan(order, order.timestamp)
    assert [p.qty for p in plans] == (
        [32, 22] if model is ImplementationShortfall else [20, 20]
    )
    assert [p.timestamp for p in plans] == [DAYS[1].value, DAYS[2].value]
    if model is not VWAP:  # direct VWAP uses retrospective volume
        assert executor.execute(order, order.timestamp).qty == sum(p.qty for p in plans)


def test_custom_planner_retains_its_own_calendar(tmp_path):
    data = _data(tmp_path, range(3), "exact")

    class Custom(TWAP):
        def plan(self, order, current_ts):
            return super().plan(order, current_ts)[1:]

    fills, _, payload, _, _ = _replay(data, Custom(data, slices=4), 80)
    assert [(t, n) for t, n, _, _ in fills] == [(DAYS[2].value, 20)]
    assert payload["summary"]["orders_accepted"] == 1
    assert payload["summary"]["quote_orders"] == 0


@pytest.mark.parametrize("side,sign", [("BUY", 1), ("SELL", -1)])
def test_direct_aggregate_cost_weights_shares_and_preserves_side(tmp_path, side, sign):
    data = _data(tmp_path, range(3), "exact")
    order = OrderEvent(DAYS[0].value, "A", 3, side)
    fill = TWAP(data, slices=2, price_impact=1).execute(order, order.timestamp)
    assert fill.qty == sign * 3
    assert fill.price == pytest.approx((2 * 101 + 102 + sign * 5) / 3)
    assert fill.slippage == pytest.approx(sign * 5 / 3)


def test_direct_aggregate_ends_at_last_successful_fill(tmp_path):
    data = _data(tmp_path, range(3), "exact")
    order = OrderEvent(DAYS[0].value, "A", 8, "BUY", "LIMIT", 101)
    fill = TWAP(data, slices=2).execute(order, order.timestamp)
    assert (fill.timestamp, fill.qty) == (DAYS[1].value, 4)
