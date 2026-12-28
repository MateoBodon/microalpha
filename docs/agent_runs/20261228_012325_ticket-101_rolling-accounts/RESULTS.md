# What the accounts show

The old rolling example overlapped dates and treated a cash reset as
a gain. Its short training windows yielded 32 zero scores. The original
[diagnosis](../20261228_004032_ticket-100_replay-guide/RESULTS.md) and
historical reports remain available.

The [new example](../../rolling-accounts.md) has seven independent test
accounts. Directly joining their balances shows +2.31%. Compounding the
returns within each account shows −10.08%. The two paths use the same
trades. Only the latter keeps the deposits out of returns.

| Synthetic test | End from 100 | What changed |
| --- | ---: | --- |
| Immediate or cancel | 89.92 | Quantities can be reduced and the fill price is capped |
| Same trades repriced | 89.40 | Charge the market model on the recorded quantities |
| Market orders | 89.22 | Rerun training and testing with the market model |

The single-account example follows a different rule. Its last trade
occurred after $999,971.04 of turnover. The next 364 marks include the
full peak-to-trough decline. A change in the borrowing bill can reverse
the sign of the result at otherwise fixed fills.

## What the pull request caught

The first report compared the ending balance to idle cash but skipped
the full baseline section. Both paths now span the entire ledger. The
passive index uses the latest list available before a decision on
3 February 2020. It buys at the next close. Independent decimal arithmetic
matched all 495 passive levels within a millionth of a dollar. Total
returns were −3.99% for the gross index, −1.14% for the net account and
zero for idle cash. The index has different exposure and costs.

A second case used four balances given by `100 * 1.0001**i` for
`i = 1, 2, 3, 4`. The original cost comparison gave a Sharpe ratio
above 17 trillion where the account printed zero. The only dispersion
came from rounding. The same issue reached the bootstrap distribution.
The shared rule now treats a range within eight units in the last place
at the gross-return scale as flat. The account still grows. Rebuilding a
summary on its own also checks the cost grid against the ledger.

## Stops and limits

- The first test run surfaced an earlier solvency failure. A quadratic
  cost of $345.2805 per share on 831 shares exhausted the small account.
  The original stress input remains a failure case. A lower-cost control
  checks the expected price. Incomplete runs retain their invalid flag.
- The first report treated sales of long positions as new borrowing.
  Reconciling the inventory reduced measured short additions from
  $402,941.39 to $401,499.95. The coverage percentage stayed at 100%
  because every synthetic symbol had a borrowing rate.
- Adding a directory to a sparse checkout removed ignored results in a
  disposable copy. The current instructions include the two focused
  tests in the initial checkout and keep each new report with its run.
- Membership is dated but stale. The schedule assumes all weekdays are
  observed. This synthetic exercise cannot validate a trading strategy.
  Each rolling account can finish with open positions.

The reference market report and Audit Lab reproduce without changing
their receipts. No licensed research sample was opened.
