# Which trades changed

## Earlier behavior

The first [engine comparison](COMMANDS.md) held the market calendar
and the early prices fixed. Removing the final two quotes for one
stock changed the first purchase under all three models. The
[fill table](RESULTS.md#four-intended-purchases) records the
quantities. The multi-stock reader delivered prices in date order
in both modes.

Eleven of the first twelve timing and accounting checks failed on
the earlier code. The strict daily guard worked with the longer
file. It missed the same outstanding order when the file ended
on the second decision date.

## Corrected behavior

- With four intended slices, the engine leaves the sizes of earlier
  trades unchanged whether four, two, one or no later quotes arrive.
  The [tests](../../../tests/test_quote_slices.py) cover exact and
  carried prices, missing sessions, partial fills, commissions, custom
  timing, short sales and a one-share order.
- A separate local check considered each subset of the next five
  observation dates. It compared the six built-in quote executors
  against independently calculated quantities and cash. It covered
  purchases, sales, whole fills and deterministic partial fills.
  The data source raised an error on any request for a future date.
  For unequal shortfall weights the check used exact integer ratios
  at an urgency setting of 0.5.
- The [configuration test](../../../tests/test_trades_jsonl.py)
  checks the files returned by `run_from_config`. In a four-part
  order for 400 shares, ending after two purchases left both
  100-share fills unchanged. The account held 200 shares. The order
  record and the run manifest agreed on 200 unfilled shares.
- The [daily guard](../../../tests/test_rebalance_admission.py)
  rejected the overlapping decision at both sample lengths. Direct
  VWAP still uses realized volume. The engine schedules equal parts.

All 18 rows of the reproduction command matched the corresponding
fills and cash in each checkout. Each pair of runs uses
the same commission rate and zero price impact.

## Test scope

Python 3.12.2 on macOS ran 449 selected tests before the configuration
example became a permanent test. A focused pass of 53 tests then
included that example and the documentation links. These totals
overlap. Ruff, Black, isort, the type check on all six changed
modules and a strict documentation build passed. The wider run also
reported warnings from the existing baseline, factor and configuration
code.

The checkout omitted files needed by the data policy, artifact,
market case and factor regression tests. The [repository workflow](../../../.github/workflows/ci.yml)
checks the full non-WRDS suite on a complete checkout. No licensed
exports or market study returns were used to select the repair.
