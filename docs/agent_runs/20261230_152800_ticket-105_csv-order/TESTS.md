# Checks on the time of a decision

The [commands and example](COMMANDS.md) use Python 3.12.2, pandas
3.1.2 and NumPy 2.5.5. The date check uses constructed rows with
known answers. No historical return is estimated from them.

## Before and after

The first test file had eight cases. Five failed on the earlier
revision. It accepted decreasing, duplicate, missing and offset-aware
timestamps. Mixed offsets failed without the expected explanation.
The three controls passed. The first repair passed 37 checks. Two more
regressions cover a one-share fill and a repeated symbol.

The final CSV test file passed all ten cases. The combined price,
event, daily panel and documentation checks passed all 40. In both
lookup modes, each valid file returned the same two earlier prices
as a file ending on the third date. The engine filled the order at
103 with a commission of 0.25 in all three chronological runs.

For a separate check, arrange four dated quotes in all 24 possible
orders. For each order, change only the fourth date’s price. Repeat
with one or two symbols and both lookup modes. The second symbol,
when present, has quotes on the first three dates in order.

- The earlier code completed 55 of the 96 pairs. In those pairs,
  changing the fourth price changed 14 earlier price histories,
  12 decisions and six fills through date three. The counts overlap.
  The other 41 pairs stopped during replay with `LookaheadError`.
- The revised code rejected all 92 out-of-order pairs at load time.
  The four ordered pairs agreed with the controls ending on date three.
  Fills on date four never enter this comparison.

## Wider test run

The first pass through the selected tests returned 397 passes and
33 failures. Three files were missing from the sparse checkout.
Restoring the rolling sample checksums, the replay reader template
and the bundle helper left one failure in the rerun. Restoring the
fold reader template resolved it. All four files came from the
same parent commit. No fixture or expected value changed.

All 430 selected tests passed across those runs. Ruff, Black, isort,
the type check on the CSV reader, the documentation link test and
the strict MkDocs build also passed. Both the account guide and the
stock study open the price-history section at the intended paragraph
on a phone and a desktop.

**Skipped locally.** Licensed-data runs remained out of scope. The
sparse checkout omitted files used by the data policy, artifact,
market case and factor regression tests. The repository workflow
runs the full non-WRDS suite with a complete checkout.
