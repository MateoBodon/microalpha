"""Event-driven backtest engine enforcing strict time ordering."""

from __future__ import annotations

import cProfile
import os
from collections import ChainMap, deque
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np

from .daily_orders import daily_orders
from .data import StrictDailyPanel
from .events import FillEvent, LookaheadError, MarketEvent, OrderEvent, SignalEvent
from .execution import ExecutionPlan


@dataclass
class _WaitingOrder:
    order: OrderEvent
    after: int
    sizes: deque[int]


class Engine:
    def __init__(
        self, data, strategy, portfolio, broker, rng: np.random.Generator | None = None
    ):
        self.clock: int | None = None
        if getattr(strategy, "strict_daily", False) and (
            not isinstance(data, StrictDailyPanel)
            or data.mode != "exact"
            or data.symbols != strategy.symbols
        ):
            raise ValueError(
                "Strict daily strategy requires a matching StrictDailyPanel."
            )
        self._daily = getattr(strategy, "strict_daily", False)
        self.data = data
        self.strategy = strategy
        self.portfolio = portfolio
        # Dated sectors override static configuration for the active snapshot.
        # Keep the changing map live without writing back into a shared config.
        self._known_sectors: dict[str, str] = {}
        sectors = getattr(strategy, "sector_map", None)
        if isinstance(sectors, dict) and hasattr(portfolio, "sector_of"):
            portfolio.sector_of = ChainMap(
                sectors, self._known_sectors, portfolio.sector_of
            )
        self.broker = broker
        self.rng = rng or np.random.default_rng()
        self._pending_equity_refresh_ts: int | None = None
        self._pending_executions: list[ExecutionPlan] = []
        self._waiting: dict[str, list[_WaitingOrder]] = {}
        self.unfilled_qty_by_reason: dict[str, int] = {}

    def run(self) -> None:
        profiler = None
        if os.getenv("MICROALPHA_PROFILE"):
            profiler = cProfile.Profile()
            profiler.enable()

        for market_event in self.data.stream():
            self._on_market(market_event)

        # Only the end of the stream establishes that there are no more quotes.
        for waiting in self._waiting.values():
            for parent in waiting:
                self._unfilled(parent.order, sum(parent.sizes), "end_of_data")
        self._waiting.clear()

        if self._pending_equity_refresh_ts is not None:
            self.portfolio.refresh_equity_after_fills(self._pending_equity_refresh_ts)
            self._pending_equity_refresh_ts = None

        if profiler:
            profiler.disable()
            # Prefer explicit artifacts dir from environment, fallback to top-level 'artifacts/'
            outdir_env = os.getenv("MICROALPHA_ARTIFACTS_DIR", "artifacts")
            output_dir = Path(outdir_env)
            output_dir.mkdir(parents=True, exist_ok=True)
            profiler.dump_stats(str(output_dir / "profile.pstats"))

    def _on_market(self, market_event: MarketEvent) -> None:
        if self.clock is not None and market_event.timestamp < self.clock:
            raise LookaheadError("out-of-order market event")

        if (
            self._pending_equity_refresh_ts is not None
            and market_event.timestamp != self._pending_equity_refresh_ts
        ):
            self.portfolio.refresh_equity_after_fills(self._pending_equity_refresh_ts)
            self._pending_equity_refresh_ts = None

        self.clock = market_event.timestamp
        self.portfolio.on_market(market_event)
        self._materialize_due(market_event)

        signals_iter: Iterable[SignalEvent] = self.strategy.on_market(market_event)
        signals = list(signals_iter)
        if self._daily and self.strategy.rebalanced_at == market_event.timestamp:
            # A name can leave today's eligibility list before its sale fills.
            # Keep its last classification for limits on remaining inventory.
            self._known_sectors.update(self.strategy.sector_map)
            if self._pending_executions or self._waiting:
                raise ValueError(
                    "A new rebalance has pending slices from the last decision."
                )
            names = {signal.symbol for signal in signals}
            for symbol, position in sorted(self.portfolio.positions.items()):
                if position.qty and symbol not in names:
                    signals.append(
                        SignalEvent(
                            market_event.timestamp,
                            symbol,
                            "EXIT",
                            meta={"target_weight": 0.0},
                        )
                    )
        order_flow = getattr(self.portfolio, "order_flow", None)
        if order_flow and signals:
            try:
                order_flow.begin_rebalance(signals, market_event.timestamp)
            except (
                Exception
            ) as exc:  # pragma: no cover - diagnostics should not fail run
                order_flow.record_error(
                    f"begin_rebalance_error: {type(exc).__name__}: {exc}"
                )
        batch = (
            daily_orders(self.portfolio, signals, market_event.timestamp)
            if self._daily and signals
            else {}
        )
        same_day_fill = False
        for signal in signals:
            if signal.timestamp < self.clock:
                raise LookaheadError("signal time < current clock")
            if signal.timestamp > self.clock:
                raise LookaheadError("signal time > current clock")

            orders: Iterable[OrderEvent]
            if self._daily:
                orders = [batch[signal.symbol]] if signal.symbol in batch else []
            else:
                orders = self.portfolio.on_signal(signal)
            for order in orders:
                quote_sizes = getattr(self.broker, "quote_sizes", None)
                sizes = quote_sizes(order) if callable(quote_sizes) else None
                if sizes is not None:
                    if not sizes or min(sizes) <= 0 or sum(sizes) != order.qty:
                        raise ValueError(
                            "Quote sizes must be positive and sum to the order."
                        )
                    parent = _WaitingOrder(order, market_event.timestamp, deque(sizes))
                    self._waiting.setdefault(order.symbol, []).append(parent)
                    if order_flow:
                        order_flow.record_broker_accept(order)
                        if hasattr(order_flow, "record_quote_order"):
                            order_flow.record_quote_order(order)
                    continue
                plans = self._plan_execution(order, market_event.timestamp)
                if not plans:
                    if order_flow:
                        reason = getattr(
                            getattr(self.broker, "executor", None),
                            "last_reject_reason",
                            None,
                        )
                        order_flow.record_broker_reject(order, reason)
                    continue
                if order_flow:
                    order_flow.record_broker_accept(order)
                for plan in plans:
                    if plan.timestamp < market_event.timestamp:
                        raise LookaheadError("planned fill before current market event")
                    if plan.timestamp == market_event.timestamp:
                        if self._daily:
                            raise ValueError(
                                "Strict daily targets cannot fill on their decision date."
                            )
                        fill = self._materialize(plan)
                        if fill is not None:
                            if order_flow:
                                order_flow.record_fill(fill, order=plan.order)
                            self.portfolio.on_fill(fill)
                            same_day_fill = True
                    else:
                        self._pending_executions.append(plan)
        if same_day_fill:
            self._pending_equity_refresh_ts = market_event.timestamp
        if order_flow and signals:
            try:
                order_flow.end_rebalance()
            except (
                Exception
            ) as exc:  # pragma: no cover - diagnostics should not fail run
                order_flow.record_error(
                    f"end_rebalance_error: {type(exc).__name__}: {exc}"
                )

    def _plan_execution(
        self, order: OrderEvent, market_timestamp: int
    ) -> list[ExecutionPlan]:
        planner = getattr(self.broker, "plan", None)
        if callable(planner):
            return list(planner(order, market_timestamp))

        # Compatibility with third-party brokers that only implement execute.
        fill = self.broker.execute(order, market_timestamp)
        if fill is None:
            return []
        return [ExecutionPlan(fill.timestamp, order, abs(fill.qty), fill)]

    def _materialize(self, plan: ExecutionPlan) -> FillEvent | None:
        materializer = getattr(self.broker, "materialize", None)
        if callable(materializer):
            return materializer(plan)
        return plan.prepared_fill

    def _unfilled(self, order: OrderEvent, qty: int, reason: str) -> None:
        counts = self.unfilled_qty_by_reason
        counts[reason] = counts.get(reason, 0) + qty
        flow = getattr(self.portfolio, "order_flow", None)
        if flow and hasattr(flow, "record_quote_unfilled"):
            flow.record_quote_unfilled(order, qty, reason)

    def _on_quote(self, event: MarketEvent) -> list[ExecutionPlan]:
        """Attempt at most one slice per parent on a new quote for this stock."""
        if not self._waiting or not getattr(event, "observed", True):
            return []
        due = []
        for parent in self._waiting.pop(event.symbol, []):
            if event.timestamp > parent.after:
                parent.after = event.timestamp
                due.append(
                    ExecutionPlan(event.timestamp, parent.order, parent.sizes.popleft())
                )
            if parent.sizes:
                self._waiting.setdefault(event.symbol, []).append(parent)
        return due

    def _materialize_due(self, market_event: MarketEvent) -> None:
        overdue = [
            plan
            for plan in self._pending_executions
            if plan.timestamp < market_event.timestamp
            and plan.order.symbol == market_event.symbol
        ]
        if overdue:
            raise LookaheadError("scheduled execution timestamp was not observed")

        due = [
            plan
            for plan in self._pending_executions
            if plan.timestamp == market_event.timestamp
            and plan.order.symbol == market_event.symbol
        ]
        if due:
            due_ids = {id(plan) for plan in due}
            self._pending_executions = [
                plan for plan in self._pending_executions if id(plan) not in due_ids
            ]
        dated = len(due)
        due.extend(self._on_quote(market_event))
        if not due:
            return
        order_flow = getattr(self.portfolio, "order_flow", None)
        applied = False
        for i, plan in enumerate(due):
            quoted = i >= dated
            if self._daily and self.portfolio.drawdown_halted:
                # Cancel a still-pending increase before observing its fill.
                # A whole slice must reduce without crossing through zero.
                held = self.portfolio.positions.get(plan.order.symbol)
                qty = held.qty if held is not None else 0
                delta = plan.qty if plan.order.side == "BUY" else -plan.qty
                if qty * delta >= 0 or abs(delta) > abs(qty):
                    if quoted:
                        self._unfilled(plan.order, plan.qty, "drawdown_halted")
                    elif order_flow:
                        order_flow.record_broker_reject(plan.order, "drawdown_halted")
                    continue
            fill = self._materialize(plan)
            if fill is None:
                if quoted:
                    reason = getattr(
                        getattr(self.broker, "executor", None),
                        "last_reject_reason",
                        None,
                    )
                    self._unfilled(plan.order, plan.qty, reason or "no_fill")
                continue
            if fill.timestamp != market_event.timestamp:
                raise LookaheadError(
                    "materialized fill timestamp differs from schedule"
                )
            if quoted:
                if abs(fill.qty) > plan.qty or fill.symbol != plan.order.symbol:
                    raise ValueError("Quote fill does not match its slice.")
                if abs(fill.qty) < plan.qty:
                    self._unfilled(plan.order, plan.qty - abs(fill.qty), "partial_fill")
                if order_flow and hasattr(order_flow, "record_quote_fill"):
                    order_flow.record_quote_fill(plan.order, fill.qty)
            if order_flow:
                order_flow.record_fill(fill, order=plan.order)
            self.portfolio.on_fill(fill)
            applied = True
        if applied:
            self.portfolio.refresh_equity_after_fills(market_event.timestamp)
