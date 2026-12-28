"""Size one synchronous batch from actual holdings at the decision close.

The limits here are order-admission tests. They reserve capacity for all
sibling orders. They do not bound the effect of subsequent prices or fees.
"""

from __future__ import annotations

import math
from collections import Counter
from typing import TYPE_CHECKING, Iterable

from .events import OrderEvent, SignalEvent

if TYPE_CHECKING:
    from .portfolio import Portfolio


def _cap(value: float | None, factor: float = 1.0) -> float:
    if value is None:
        return math.inf
    if not math.isfinite(value) or value < 0:
        raise ValueError("Daily admission limits must be finite and nonnegative.")
    return float(value) * factor


def _scale(available: float, requested: float) -> float:
    if requested <= 0:
        return 1.0
    return min(1.0, max(0.0, available) / requested)


def _reserve(
    current: dict[str, int],
    targets: dict[str, int],
    prices: dict[str, float],
    *,
    net_limit: float,
    gross_limit: float,
    turnover_left: float,
) -> dict[str, int]:
    """Reserve reductions before entries. Never spend the proceeds of a pending exit.

    For any subset of fills, the most positive net value is bounded by
    the current value plus every buy and no sale. The most negative uses
    the opposite subset. A reversal counts as a reduction to zero and an
    entry in the new direction. Both pieces form one signed order.
    """
    value = {s: current[s] * prices[s] for s in current}
    net = math.fsum(value.values())
    gross = math.fsum(abs(v) for v in value.values())
    room = {1: max(0.0, net_limit - net), -1: max(0.0, net_limit + net)}
    allowed = dict.fromkeys(current, 0)
    reduce = {}
    increase = {}
    for name, old in current.items():
        target = targets[name]
        if old * target < 0:
            reduce[name], increase[name] = -old, target
        elif abs(target) <= abs(old):
            reduce[name], increase[name] = target - old, 0
        else:
            reduce[name], increase[name] = 0, target - old

    for entry, leg in ((False, reduce), (True, increase)):
        if entry:
            for name in leg:
                if allowed[name] != reduce[name]:
                    leg[name] = 0
        requested = {s: q * prices[s] for s, q in leg.items()}
        total = math.fsum(abs(v) for v in requested.values())
        scale = _scale(turnover_left, total)
        if entry:
            scale = min(scale, _scale(gross_limit - gross, total))
        for sign in (1, -1):
            amounts = {s: abs(v) for s, v in requested.items() if v * sign > 0}
            fraction = min(scale, _scale(room[sign], math.fsum(amounts.values())))
            spent = []
            for s in amounts:
                qty = int(abs(leg[s]) * fraction)
                allowed[s] += sign * qty
                spent.append(qty * prices[s])
            debit = math.fsum(spent)
            room[sign] -= debit
            turnover_left -= debit
    return allowed


def daily_orders(
    account: Portfolio, signals: Iterable[SignalEvent], timestamp: int
) -> dict[str, OrderEvent]:
    """Apply posted limits jointly and keep volatility sizing below the target."""
    signals = list(signals)
    names = {s.symbol for s in signals}
    active = {s: p.qty for s, p in account.positions.items() if p.qty}
    if len(names) != len(signals) or not set(active).issubset(names):
        raise ValueError("A daily decision must name each holding once.")
    if account.current_time != timestamp or any(
        s.timestamp != timestamp for s in signals
    ):
        raise ValueError("Daily decisions must match the current clock.")
    if account.vol_target_annualized:
        raise ValueError(
            "Use the daily capital policy instead of portfolio volatility scaling."
        )
    equity = float(account.last_equity)
    if not math.isfinite(equity) or equity <= 0:
        raise ValueError("Daily admission needs positive equity.")
    prices = {}
    targets = {}
    current = {}
    name_limit = _cap(account.max_single_name_weight, equity)
    for signal in signals:
        name = signal.symbol
        price = account.data_handler.get_latest_price(name, timestamp)
        if price is None or not math.isfinite(price) or price <= 0:
            raise ValueError("Missing or invalid decision price.")
        prices[name] = price
        old = current[name] = active.get(name, 0)
        weight = float((signal.meta or {})["target_weight"])
        if not math.isfinite(weight):
            raise ValueError("Daily weights must be finite.")
        amount = min(name_limit, abs(weight) * equity)
        qty = int(amount / price)
        if account.capital_policy and qty:
            limit = account.capital_policy.size(
                name, signal.side, price, qty, account, timestamp
            )
            qty = min(qty, max(0, int(limit)))
        target = -qty if weight < 0 else qty
        if account.drawdown_halted:
            target = (
                0 if old * target <= 0 else (old if abs(target) > abs(old) else target)
            )
        targets[name] = target

    # Existing slots remain occupied until sales actually fill. Where more
    # new names than slots qualify, prefer larger requests, then ticker.
    if account.max_positions_per_sector is not None:
        sector = {s: account.sector_of.get(s, "UNKNOWN") for s in names}
        slots = Counter(sector[s] for s in active)
        ranked = sorted(names, key=lambda s: (-abs(targets[s]) * prices[s], s))
        for s in ranked:
            if s in active or not targets[s]:
                continue
            industry = sector[s]
            if slots[industry] >= account.max_positions_per_sector:
                targets[s] = 0
            else:
                slots[industry] += 1

    deltas = _reserve(
        current,
        targets,
        prices,
        net_limit=_cap(account.max_exposure, equity),
        gross_limit=min(
            _cap(account.max_gross_leverage, equity),
            _cap(account.max_portfolio_heat, equity),
        ),
        turnover_left=_cap(account.turnover_cap) - account.total_turnover,
    )
    orders = {}
    flow = account.order_flow
    for signal in signals:
        name = signal.symbol
        delta = deltas[name]
        if not delta:
            if flow:
                flow.record_order_drop("daily_limit_or_target_met", signal=signal)
            continue
        order = OrderEvent(timestamp, name, abs(delta), "BUY" if delta > 0 else "SELL")
        if flow:
            if delta != targets[name] - current[name]:
                flow.record_order_clip("shared_daily_capacity", signal=signal)
            flow.record_order_created(order, signal=signal)
        orders[name] = order
    return orders
