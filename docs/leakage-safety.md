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

## How a cash reset looks like a gain

An [older simulation](agent_runs/20261228_004032_ticket-100_replay-guide/RESULTS.md)
finished Friday, 13 November 2020 near $817,738. A new simulation began
with $1 million. Joining the balances made Monday look like a gain of
22.29%. Keeping only one copy of a shared date still left that jump.

[Print the current boundary returns](examples.md#inspect-fold-boundaries).
The schedule now assigns each test date to exactly one account. At the
first mark, the denominator is that account’s opening cash. This is why
the [current example](rolling-accounts.md) has a different date and
balance from the original diagnosis.

## Three dates behind a monthly order

A time such as `2020-02-29` in the old `rebalance_date` field is the
month’s label. The strict daily report also records `period_end`,
`snapshot_date`, `prices_through` and `decision_at`. In the single-account
sample, the February decision was on 3 February. The last observed prices
came from 31 January. The portfolio used the 3 February close for sizing.
The first fills were on 4 February.

In the [rolling example](rolling-accounts.md), changing a future price or
membership list must leave earlier decisions and account balances alone.
The last available list can still be months old. The sample assumes a
known panel of six symbols and one complete observation on each weekday.
It cannot tell us whether a delisted security disappeared from a real
vendor’s file.

The training data need history before the first scoring day. Without
that history the earlier grid produced four zero scores in each of eight
windows. A successful optimization must disclose exclusions and enough
observations to support its score. The current run preserves all four
candidate series for each of seven training windows.

## The separate market ledger

The [market case](market-case.md#the-clock-is-part-of-the-model) shifts
exposure by one observation and checks the previous decision against each
execution. Its years summarize a continuous path. They do not call the
rolling simulator. The shift is a modeling assumption. A historical factor
file cannot tell us when an original release was available to trade.
