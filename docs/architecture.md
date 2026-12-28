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

## Two ways to account for time

A [single run](examples.md#run-the-sample-portfolio) follows one book.
A [rolling run](rolling-accounts.md) trains four candidates in each window
of the example, selects from those training scores and resets both cash
and inventory for the next test. The `FoldIndex` object compounds returns
inside each account before moving to the next. It stores the original balances
and the linked levels together.

The strict daily path waits for the complete panel. It prices the carried
shorts at today’s close, charges one day of borrowing, applies scheduled
fills and records a mark. The strategy can then size orders. The
[clock guide](leakage-safety.md) distinguishes the prices used to rank
stocks from the close used to size a position.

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
4. The ordinary event path calls `portfolio.on_signal(signal)`. The
   strict daily path sizes the batch with `daily_orders`. Both routes
   pass accepted orders to the broker for scheduling.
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

The daily planner reserves net, gross and turnover capacity at decision
prices before issuing a batch. When a portfolio sector limit is set,
a name keeps its slot until the exit fills. This is conservative. Two offsetting orders can fit
together and still fail if either fill by itself would exceed the limit.
Prices can change after the decision.

The calculation uses filled positions. Outstanding slices can still change
that position, so account for pending orders before repeating a target.
The older `weight` field sizes an order directly. See the [API guide](api.md)
for feature availability checks and the [examples](examples.md) for a run
you can inspect.
