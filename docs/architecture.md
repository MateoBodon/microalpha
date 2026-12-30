# Returns across separate accounts<span id="did-the-account-earn-that-return"></span>

A portfolio can finish a test with a loss and still show a jump in
wealth when the next test begins. The jump can come entirely from a
new deposit. The simulator keeps each account's opening cash so that
only the investment return enters the linked series.

The [US market study](market-case.md) uses a single continuous account.
The turn of the year leaves its holdings intact. The rules below apply to the
separate event simulator, which can start each test with fresh cash
and no positions.

## Link returns across accounts

Let `C` be the cash that funded a test and `V` the account value after
fills, fees and the day's mark. Calculate returns inside each account
before joining the tests.

```text
First return  = V(first close) / C − 1
Later return  = V(today) / V(previous close in this test) − 1
Linked level  = previous linked level × (1 + return)
```

The first return includes opening costs. Dividing by the preceding
account's closing balance would turn a change in funding into a gain
or loss. The `linked_independent_folds_v1` format preserves the test
identifier, opening cash and local balance alongside the linked index.

A test can end with open positions. A continuous strategy would have
to carry them or pay to sell them. The linked accounts leave those
transition costs unresolved.

## Trace one decision

Start with the [price history](leakage-safety.md#prices-in-file-order).
With forward filling, the simulator can mark a holding using its
last known price when a different stock trades. For a delayed fill,
the CSV reader looks for the next timestamp in the ordered file for
the stock being traded.

1. **Check the information set.** Compare the membership snapshot,
   the last price used to rank securities and the decision timestamp.
   A month-end label can describe a period even if the decision came
   earlier. An eligible list can also be too old to represent the market.
2. **Apply fills that are due.** The engine updates the portfolio
   for the current event and handles scheduled fills for this symbol
   and timestamp before the strategy sees the event.
3. **Size the next orders.** The strict daily planner starts from
   filled holdings and reserves room for the batch at decision prices.
   A pending sale cannot release capacity before it fills. Price changes
   and fees can still take marked holdings beyond the sizing limits.
4. **Check the execution clock.** A new strict daily order cannot
   fill on its decision date. Other execution models can permit
   same-event fills. Even a delayed schedule assumes that future
   event times are known. A halt or delisting can break that assumption.

<a id="interpret-the-output"></a>

## Training and test windows

The scheduler accepts complete, nonoverlapping tests. Training periods
can overlap. The training length measures calendar days between
inclusive endpoints. The testing length counts calendar dates.
[Check the observed dates](rolling-accounts.md) before interpreting
either length as a number of trading sessions.

Each training window has its own candidate scores and resampled maxima.
Pooling those maxima cannot establish significance for the linked test
returns. Keep them with the training period that produced them.

The [simulator timing study](benchmarks.md) measures a different workload.
These accounting repairs came after the revision used by the
[market verifier](reproducibility.md). The verifier reconstructs the
factor arithmetic directly without sending orders through this engine.
