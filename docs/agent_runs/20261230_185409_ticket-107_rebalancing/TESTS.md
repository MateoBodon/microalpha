# Checks on the rebalancing comparison

## Independent calculation

A second implementation kept separate dollar balances for stocks and
cash. It found the trade by bisection and charged the order before
computing the next return. The largest absolute difference across
154 comparable measures was below `2e-14`. A separate annual calculation
confirmed the nine period returns, the change in ranking when 2017 is
omitted and the results of opening new accounts before the first return
in 2018. Both calculations use the same underlying report.

The [regression tests](../../../tests/test_rebalance.py) cover purchases,
sales, price drift, monthly trading, borrowing and position limits.
They change later returns and targets while holding earlier trades
fixed. A changed receipt stops the calculation before it opens a ledger.
The test using the repository’s receipt also checks that altered metrics
are rejected before any daily observations are read.

## Reproduction

On macOS with Python 3.12.2, two installations from source passed
`pip check` and the market report verifier. The first installation
started Matplotlib’s font discovery when asked for verifier help.
After deferring plot imports, the commands produced identical output
without creating a font cache. The same chart fixtures rendered to
identical PNGs, including the missing-statistic and error states.

The targeted tests in [Commands](COMMANDS.md) passed in a sparse
checkout. The first replay run stopped because the checkout lacked
`scripts/replay_reader.html`. After restoring the exact file from the
parent revision, the affected test and the remaining cases passed.
The repository workflow runs the non-WRDS suite on a full checkout.

Ruff, Black and isort passed on the edited Python files. Mypy passed
on the workflow’s files and on both market calculation modules.
Checking the two plotting modules more broadly showed the same five
type diagnostics with the parent sources and the changed ones. They
concern numeric conversions, factor rows and the equity series.

## Report versions

The first hosted build flagged the original receipt’s SHA-256 value.
Checking it against both revisions exposed a compatibility issue.
The [July source](https://github.com/MateoBodon/microalpha/blob/35b5353144adf2a53e03206be183e95b1491cc78/src/microalpha/market_case.py)
and the [later revision](https://github.com/MateoBodon/microalpha/blob/1a2910133d75fcc873748cac9ab178553a617d1d/src/microalpha/market_case.py)
differ in how they check for nonfinite inputs. Their receipts identify
different source files but agree on all nine output files. The comparison
now accepts either published receipt, records which one it read and
rejects a changed ledger. Both versions produced the same estimates.

## Annual comparison

The guide built with strict link checking. At phone and desktop widths
the yearly bars, selected periods and annual returns agreed with the
independent calculation. The keyboard controls and touch targets
worked across both schedules. The CSV gives the same nine periods in
every view. The [example](../../reproducibility.md#trading-costs-and-timing)
recovered both annual gaps after omitting 2017 or 2020.
