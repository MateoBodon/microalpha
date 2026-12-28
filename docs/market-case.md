# What did targeting volatility change?

The worst decline was 15.31% for the volatility target and 34.22% for
the US market. The strategy also earned less. The sample gives no
clear evidence of higher risk-adjusted performance.

The comparison covers 2,198 sessions from January 2017 to September 2025.
Target uses the previous 21 sessions to size the next position, targets
10% annual volatility and caps exposure at 1.5×. Static holds a constant
fraction of the market. The target column is net of modeled costs.

| Measure | Target | Market | Static |
| --- | ---: | ---: | ---: |
| Return¹ | 11.77% | 15.14% | 10.67% |
| Volatility¹ | 11.37% | 19.25% | 12.03% |
| v0.3 ratio | 1.0362 | 0.8290 | 0.9030 |
| Sharpe¹ | 0.8275 | 0.7058 | 0.7058 |
| Drawdown | −15.31% | −34.22% | −22.38% |

¹ Annualized. Sharpe uses excess returns over daily cash. Drawdown includes
the starting balance.

## Why the static benchmark loses its apparent advantage

The frozen v0.3 charts and `sharpe` field use `sqrt(252) × mean(r) / sd(r)`
on daily **total** returns. The replay subtracts daily `RF` from every
series before computing both the arithmetic mean and sample standard
deviation. The static benchmark's excess return is the market excess
return multiplied by 0.625002 (rounded). That factor cancels in the
ratio. Its apparent Sharpe advantage of 0.07 disappears. The replay
also includes starting wealth in drawdown, which protects against a
loss on the first day. The released drawdowns agree at displayed precision.

| Expected block, sessions | Net strategy minus either benchmark | Paired 95% interval |
| ---: | ---: | ---: |
| 5 | +0.122 | −0.261 to +0.474 |
| 15 | +0.122 | −0.240 to +0.478 |
| 60 | +0.122 | −0.215 to +0.422 |

[![The same point estimate lies inside three intervals that include zero](assets/replay_intervals.svg)](assets/replay_intervals.svg)

The middle interval runs from −0.240 to +0.478. The same data are consistent
with a disadvantage or an advantage. Changing the average block length
preserves this uncertainty.

These descriptive percentile intervals resample the realized paths jointly
using 1,024 circular stationary bootstrap draws per block length. Random
restarts have probability `1 / length`. Seeds combine 20260715 and length.
The 15-session setting follows the original selection test. The other two
are sensitivity checks. Undefined ratios and intervals are reported as null.
The calculation conditions on the observed strategy and sample. It assumes
stationarity and does not adjust Sharpe for strategy selection, refit the
policy or produce a new holdout. The original four-lookback test addresses
**mean differential return** and gives `p=0.4665`.

[![Out-of-sample equity and drawdown](assets/market_case/equity_drawdown.svg)](assets/market_case/equity_drawdown.svg)

## Challenge the verifier

Start with [a fresh installation](index.md). Run these checks from the
repository root.

```bash
python -m microalpha replay-test
python -m microalpha verify docs/assets/market_case --require-market
```

The first command generates two years of calibration history and 521
evaluation weekdays. It makes one mistake in each copy of a clean
synthetic report, then recomputes the hash. An early decision date,
a plausible but wrong exposure and an omitted cost all pass a file
integrity check. The v1 validator accepted all 16 altered reports.
The replay rejected each and accepted the control.

[Try the edits one by one](assets/replay.html)

The second command checks the published report. The ledger alone supports
2,178 complete volatility windows, 2,177 lagged exposures and 2,176 pairs
of reconstructed weights for turnover. It records enough information to
check return arithmetic and the individual costs on every row. A decision
must be dated to the previous observation. The verifier also checks the
scenario, sample dates, annual periods and the summaries for five paths.
For the original `max_drawdown`, measurement starts at the first close.
The additional `drawdown_from_initial_capital` includes starting wealth.

Daily returns are printed to nine decimals. Most summaries use six. With
positive wealth, the growth factor between any two dates is nondecreasing
in each return. Moving every return by half a rounding unit in either
direction bounds compound growth and peak-to-trough losses. The verifier
also propagates rounding through volatility, ratios and total cost.

### How many draws beat the strategy?

For this ledger, rounding leaves only one possible count. Of the 1,999
stored bootstrap maxima, 932 equaled or exceeded the observed score.
The finite-sample adjustment gives `(932 + 1) / (1999 + 1) = 0.4665`.

The original test floors both the score and simulated maxima at zero.
A score of exactly zero counts all draws. A printed zero could have been
slightly positive. When the available precision leaves room for different
counts, the verifier reports the range.

With the corresponding factor CSV available, repeat the calculation from
the input. The [reproduction guide](reproducibility.md) covers the
checkout, numerical edge cases and optional comparisons.

```bash
python -m microalpha verify docs/assets/market_case \
  --input data/factors/ff5_mom_daily.csv --resample-seed 20260715
```

The UTF-8 input must include `date`, `Mkt_RF` and `RF`. Use decimal daily
returns and `YYYY-MM-DD` or `YYYY/MM/DD` dates. With just `--input` the
verifier checks the digest and schema, recalibrates the static weight
from pre-2017 data, reconstructs the initial position and checks the
observed scores for all four lookbacks. It also checks which column won
before rounding and verifies the sign of a score near zero. Even a
negative zero supplied in both files can be wrong. Look for `source_replayed`.

Adding `--resample-seed` checks the maxima in order, the count before
rounding and the four endpoints of the original confidence intervals.
The receipt omits the seed. The example tests the generator's default,
20260715. A match shows that this seed reproduces the published numbers.

Read `skipped_checks` and `outside_scope` for every run. The checks cannot
authenticate the receipt, date a data release or validate the chart text.
The publisher and labels in the frozen report apply to the reference
snapshot alone.

## The clock is part of the model

For session `t`, the volatility estimate includes returns only through the
close of `t`. The target is shifted by one full observation and becomes the
executed exposure on `t+1`. The tracked daily ledger records both
`signal_available_date` and execution `date`. The verifier rejects any row
where the first is not strictly earlier than the second. These are modeled
observation dates. The historical factor snapshot does not establish when
an investor could have obtained point-in-time vintages or entered at the
price used to compute a close-to-close return.

The ledger uses the following return identity.

```text
gross(t) = RF(t) + executed_weight(t) × Mkt_RF(t)
net(t)   = gross(t) - commission(t) - half_spread(t) - impact(t)
```

No date-`t` return can alter date-`t` exposure. The serialized cost identity
must reconcile within `5e-9`—less than 0.00005 bp—on every clean reproduction.

## How the comparison charges for trading

The target can borrow at RF up to 1.5× market exposure. The static
portfolio holds about 62.5% in the market and the rest in cash. Its
weight was chosen using 2010–2016 data to aim for the same risk level.
Realized volatility differs across the two portfolios. The unscaled
market shows the cost of giving up exposure.

Costs apply to changes in target weight. The model ignores weight drift
and gives both benchmarks frictionless execution. For a $1 million
portfolio it charges 0.35 basis points in commission, 0.50 in half-spread
and square-root impact with assumed average daily volume of $20 billion.
Annual turnover of 7.13× costs 6.2 basis points a year in this model.
The [original report](assets/market_case/metrics.json) also shows five
times the modeled cost.

## What counts as a year?

Each row in the [annual table](assets/market_case/folds.csv) summarizes
part of the same path. The last year ends in September. The primary
lookback stays at 21 sessions. For the selection test, the 42-, 63- and
126-session alternatives enter alongside it. Each candidate's return
minus the static return is centered under the null. The same dates are
resampled for every candidate.

The separate [rolling simulator](leakage-safety.md) starts new accounts
in different windows. Its historical output has a cash reset error. The
annual summaries here do not restart the portfolio.

## Data lineage

[![Source, clock, cost, inference, and artifact lineage](assets/market_case/data_lineage.svg)](assets/market_case/data_lineage.svg)

The study uses a daily factor snapshot from the Kenneth R. French Data
Library. The [manifest](assets/market_case/data_manifest.json) identifies
the source, units, availability assumption and digest for 3,960 rows from
4 January 2010 through 30 September 2025. A factor return cannot establish
tradable prices, stock-level survivorship or capacity. The study uses no
restricted confirmation data.

## Rebuild the interval chart

The [reproduction guide](reproducibility.md) shows how to regenerate the
reports in a scratch directory and compare all fifteen files. The plotting
script below reads the checked summary and verifies the reference receipt
before drawing the intervals.

```bash
python -m microalpha verify docs/assets/market_case --require-market | python scripts/plot_market_replay.py > replay.svg
cmp replay.svg docs/assets/replay_intervals.svg
```

## Machine-readable artifacts

| Artifact | Purpose |
| --- | --- |
| [`metrics.json`](assets/market_case/metrics.json) | Baselines, uncertainty, costs, and claim layers |
| [`daily.csv`](assets/market_case/daily.csv) | Decision/fill clocks, weights, costs, and returns |
| [`folds.csv`](assets/market_case/folds.csv) | Calendar-year summaries of one path |
| [`selection.json`](assets/market_case/selection.json) | Every tried lookback and corrected inference |
| [`data_manifest.json`](assets/market_case/data_manifest.json) | Source, hash, schema, dates, and boundaries |
| [`artifact_schema.json`](assets/market_case/artifact_schema.json) | Required files, keys, and columns |
| [`receipt.json`](assets/market_case/receipt.json) | Generator, input, and artifact hashes |

## Interpretation

Codex implemented and tested the independent verifier and wrote the replay
analysis. A separate Codex review found false passes for exact zero
thresholds and altered report summaries. Regression tests cover those cases.

The released receipt and original generator remain unchanged. The replay adds
an independent check of the historical arithmetic. It cannot establish an
executable signal, capacity, future returns or point-in-time source availability.
