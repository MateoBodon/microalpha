# What could the strategy know at the time?

Three clocks matter. The data provider dates an observation. The strategy
sees it and decides what to trade. The broker fills an order. Sorting the
rows by observation date only answers the first question.

## A revision that arrives too late

Suppose a company reports earnings on Monday and corrects them on Thursday.
A backtest run on Friday can easily put the correction in Monday’s row.
Even a perfect next-day execution rule would then trade on information
that was unavailable on Tuesday.

[Audit Lab](audit-lab.md) creates a version of this error. The
[API example](api.md#reject-a-late-observation) rejects an observation
whose availability time exceeds the decision time. A false availability
timestamp supplied by the data provider will still pass.

## Where an order can fill

The [event engine](architecture.md#follow-one-order) rejects out-of-order
market events and requires the strategy to use the current event timestamp.
For the ordinary next-tick path, a planned slice has a quantity and due
time. The broker reads the fill price only when the matching event arrives.
Another symbol's tick cannot release it. While it waits, the pending order
cannot change cash or positions.

The [clock tests](https://github.com/MateoBodon/microalpha/blob/225fa689abb08fd8df77d008eb5c37942d20249a/tests/test_tplus1_execution.py)
cover guarded price reads, asynchronous symbols and a missing next tick.
They do not prove that every executor or input is causal. For example, the
built-in schedule can use future event times to divide an order among the
remaining ticks. That presumes the schedule is known in advance. A halt or
delisting can violate that assumption. A custom executor needs its own tests.

The limit-order-book path normally defers posting a prepared fill to the
next market timestamp. The configuration `lob_tplus1: false` permits
same-bar posting. A queue test can verify price and arrival priority
without establishing that a historical book could have provided the
modeled liquidity.

## Why the rolling report is on hold

On 13 November 2020, one synthetic test finished near $817,738. The next
test started with $1 million. Differencing the two balances recorded a
gain of about 22.29%. The deposit came from the simulator.

[Print the boundary balances](examples.md#inspect-fold-boundaries) in the
pinned checkout. Both windows include their shared date. Keeping only
the first close for that date still leaves the next account's cash reset
in the returns. A per-account balance check will miss the join.

Two more checks matter before using the flagship strategy.

- A month-end universe snapshot can enter an earlier decision that month.
  Change a future snapshot and verify that every earlier decision stays
  fixed.
- A short training window can leave every candidate without enough history.
  The bundled example produced four zero scores in each of eight windows.
  A tie does not demonstrate successful model selection.

These findings also limit what the old single-run strategy example can
establish. Preserve the old files for diagnosis. Neither example supports
a claim about returns.

## The separate market ledger

The [market case](market-case.md#the-clock-is-part-of-the-model) shifts
exposure by one observation and checks the previous decision against each
execution. Its years summarize a continuous path. They do not call the
rolling simulator. The shift is a modeling assumption. A historical factor
file cannot tell us when an original release was available to trade.
