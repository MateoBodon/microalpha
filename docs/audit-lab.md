# How to make a useless strategy look good

Start with 128 random strategies. Look at all 756 days of returns. Keep
the winner and report its annualized Sharpe of 1.38. The arithmetic is
right. The model got to see its own exam.

Audit Lab deliberately makes four common mistakes. Every return here
comes from a synthetic example. The size of each effect depends on the
example. The lesson is how to catch it.

[![Four synthetic comparisons of data timing, execution, costs and selection](assets/audit_lab/audit_lab.svg)](assets/audit_lab/audit_lab.svg)

## Run all four experiments

Use the [pinned installation](index.md#try-the-checks). The generator runs
offline and uses NumPy arrays with seed `20260715`.

```bash
python -m microalpha audit-demo --out scratch/audit
python -m microalpha verify scratch/audit
```

The second command compares the files with their receipt. Its scope is
`receipt_hashes_only`. The [reproduction guide](reproducibility.md)
shows how to compare your run with the published files.

## Four ways to change the answer

### Choose the winner after the race

Ranking all 128 candidates on the full sample picks `noise_102`.
Instead, rank them on the first 504 dates and then open the last 252.
The chosen model is now `noise_089`. Its Sharpe on those last dates
is −1.28. These are different models evaluated over different spans.
The gap between the numbers is an illustration of selection risk,
not an estimate of its average size.

A second check asks how surprising the best mean return is when the
whole family is considered. Center each candidate relative to zero
and resample the same dates for every candidate in a draw. The
[max-statistic test](api.md#compare-two-candidates-against-one-benchmark)
gives p = 0.601 for the noise family. A separate planted positive
control gives p = 0.001. One planted effect cannot establish power
against smaller effects.

### Trade on a future revision

The revised feature contains today's return and becomes available
two sessions later. The invalid calculation gets a Sharpe of 20.53.
Enforce `available_at <= decision_at` and all 756 late observations
are blocked. Using only the available information gives −0.17.
The [API example](api.md#reject-a-late-observation) identifies the
offending rows.

### Fill at a price you just observed

Using a return to choose a position that already earned that return
gives a Sharpe of 21.89. Waiting one observation gives 0.17.
This demonstration shifts an array. A separate [execution test](https://github.com/MateoBodon/microalpha/blob/225fa689abb08fd8df77d008eb5c37942d20249a/tests/test_tplus1_execution.py)
guards price reads and checks cash and positions while a fill is pending.

### Leave out costs

The gross strategy scores 0.57. Deduct commission, half-spread, impact
and borrow each day and it scores −0.68. For this fixture the largest
absolute difference between the net return and gross less those four
components is zero. The rates are chosen for the example. A real trade
would need its own cost model.

## Examine the evidence

The [four-row table](assets/audit_lab/comparison.csv) gives the precise
comparisons. The [full results](assets/audit_lab/audit_results.json)
identify both selected candidates, each cost and the test outcomes.
The [data flow](assets/audit_lab/data_lineage.svg) traces the steps to
the [receipt](assets/audit_lab/receipt.json). For an application that
generates its own report, use the [Python example](api.md#generate-a-report).
