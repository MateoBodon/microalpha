# Architecture

Microalpha has three paths through the code. Pick the one that answers
your question.

| Question | Entry point | Evidence |
| --- | --- | --- |
| When does an order affect the portfolio? | `run` | Event simulation, trades and equity |
| Do the synthetic controls expose known errors? | [Audit Lab](audit-lab.md) | Paired examples with deliberately injected mistakes |
| Can a second implementation reconcile a daily ledger? | [Market Risk Case](market-case.md) | Recorded decisions, exposures, costs and annual results |

The market generator computes its own daily paths. Replaying that ledger
checks its recorded arithmetic. To test the broker or the strategy callback,
use the event engine.

## Follow one order

Call `run()` on `microalpha.engine.Engine(data, strategy, portfolio, broker, rng=None)`.
The usual broker is `microalpha.broker.SimulatedBroker(executor)`. Its
`plan` and `materialize` methods separate scheduling from filling.

Suppose a strategy requests five shares on Monday. The next two events
for that symbol arrive on Tuesday and Thursday. A two-slice TWAP plan
assigns three shares to Tuesday and two to Thursday. Wednesday's event
for another symbol cannot release Thursday's slice.

1. The data handler streams a `MarketEvent`. `Engine` rejects a timestamp
   earlier than its clock. Multiple symbols can share a timestamp.
2. The portfolio marks its positions. The engine processes queued slices
   matching both the symbol and the time. A fill updates the portfolio
   before the strategy sees this event.
3. The engine calls `strategy.on_market(event)`. Each returned `SignalEvent`
   must have the current timestamp.
4. `portfolio.on_signal(signal)` sizes orders using the current price,
   positions and risk limits. The broker asks the executor to plan slices.
5. The engine queues future plans. A slice due on the current event can
   fill immediately if the executor permits it. A plan dated before the
   event raises `LookaheadError`.

The schedule uses the timestamps available in the data handler. With
fewer future events, TWAP divides the quantity among the remaining ones.
With none, it returns an empty plan. Execution can still reject a planned
slice when the event arrives.

## Inspect the schedule

The bundled ALFA sample lets you check the split without filling an order.
Run this from the repository root.

```python
from pathlib import Path

from microalpha.data import CsvDataHandler
from microalpha.events import OrderEvent
from microalpha.execution import TWAP

data = CsvDataHandler(Path("data/sample/prices"), "ALFA", mode="exact")
event = next(data.stream())
order = OrderEvent(event.timestamp, event.symbol, qty=5, side="BUY")
plans = TWAP(data, slices=2).plan(order, event.timestamp)
assert [plan.qty for plan in plans] == [3, 2]
assert event.timestamp < plans[0].timestamp < plans[1].timestamp
assert all(plan.prepared_fill is None for plan in plans)
```

The standard market-data planners defer price lookup until the due event.
`VWAP.plan` also splits quantities evenly. Its direct `execute` method
can use realized future volumes for an offline comparison. Keep that
method out of trading decisions. The order-book simulator is a separate
case. It can match against the current book and defer applying the fill.

## Rebalance from filled holdings

A signal with `meta={"target_weight": 0.2}` and no explicit `qty` requests
a position worth 20% of equity. With equity of 1,000 and a price of 20,
the target is ten shares. Holding six calls for a buy of four before risk
limits. Holding ten calls for no order.

The calculation uses filled positions. Outstanding slices can still change
that position, so account for pending orders before repeating a target.
The older `weight` field sizes an order directly. See the [API guide](api.md)
for feature availability checks and the [examples](examples.md) for a run
you can inspect.
