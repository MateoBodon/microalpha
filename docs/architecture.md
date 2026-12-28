# Did the account earn that return?

A new deposit can make a losing account look profitable. To measure
what the portfolio earned, compare the closing balance with the capital
that actually funded that session.

The [US market study](market-case.md) follows one continuous portfolio.
Its annual summaries share the same history. Microalpha's rolling
simulator can instead start each test with cash and no inventory.
That changes the denominator on the first day of every test.

## Link returns across accounts

Let `C` denote an account's opening cash and `V` its value after fills,
fees and the day's mark. The `linked_independent_folds_v1` format records
the test identifier, opening cash and local balance alongside the
linked index.

```text
First return of a test = V(first) / C − 1
Later return           = V(today) / V(previous observation in this test) − 1
Linked level today     = previous linked level × (1 + today's return)
```

Using opening cash as the denominator captures any first-day costs.
Dividing that mark by the preceding account's closing balance would
count the change in funding as a gain or loss.

The schedule admits complete, nonoverlapping test windows. Training
windows may overlap. The training length measures the distance in
calendar days between inclusive endpoints. The testing length counts
calendar dates. Check actual observations before interpreting either
setting as a number of sessions.

An account can finish with open positions. A continuous strategy would
have to carry them or liquidate them and pay the costs. Linking the
returns answers how the separately funded tests performed. It leaves
the cost of that transition unresolved.

## Trace one decision

In the strict daily path, inspect the membership date, last price used
to rank securities and decision time separately. A month-end label can
describe a period even when the decision came earlier. A list can be
old enough to use and still be too stale to represent the market.

The engine updates the portfolio and applies scheduled fills for the
current symbol and timestamp before the strategy sees the event.
The daily planner sizes orders from filled holdings and reserves room
for the batch at decision prices. A pending sale cannot release that
capacity before it fills. Prices and fees can still move the marked
portfolio beyond the limits used for sizing.

A scheduled slice can only use the matching event. Other execution
models can permit same-event fills. A schedule based on future event
times presumes those times are known. A halt or delisting can break
that assumption.

## Interpret the output

Each training window has its own candidate scores and resampled
maxima. Pooling those maxima cannot test the performance of the
linked returns. Keep the training evidence with its window.

These conventions describe the revised simulator. They postdate the
revision used to reproduce the market study. The earlier
[market verifier](reproducibility.md) follows the factor arithmetic
directly and never routes an order through this engine. Codex
implemented and checked the simulator repairs.
