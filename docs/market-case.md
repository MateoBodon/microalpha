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

![The same point estimate lies inside three intervals that include zero](assets/replay_intervals.svg)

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

![Out-of-sample equity and drawdown](assets/market_case/equity_drawdown.svg)

## Challenge the verifier

```bash
python -m microalpha replay-test
python -m microalpha verify docs/assets/market_case
# For a trusted local source with calibration history
python -m microalpha verify docs/assets/market_case --input data/factors/ff5_mom_daily.csv
```

A generator can hash its own mistake. The first command simulates two
calibration years and 521 evaluation weekdays, checks a clean report, then
changes one field at a time and recomputes the file hash. Examples include
a stale decision date, an incorrect exposure, an empty cost and a wrong
benchmark. The v1 validator rejected 0 of these 16 cases. The independent
public verifier rejected all 16. These are injected faults.

The ledger alone supports 2,178 complete volatility windows, 2,177 lagged
exposures and 2,176 independently reconstructed turnover pairs. It also
supports checking every day's return arithmetic and component costs.
The replay requires the previous observation as the signal date. It checks
the signal and execution clocks, fixed rule, scenario parameters, sample
limits, annual folds and aggregate costs. It reconciles each summary for
the net, gross, stressed, market and static paths. The historical
`max_drawdown` starts at the first close. The separate
`drawdown_from_initial_capital` includes initial wealth.

The daily CSV rounds returns to nine decimals and most summaries to six.
For positive wealth, cumulative growth and every peak-to-trough growth
factor are monotone in each return. The replay shifts each return down and
up by half a rounding unit to bound compounded returns and drawdown. It
also propagates rounding through volatility, ratios and cost totals.

The verifier checks the primary differential statistic and compares the
reported p-value with 1,999 recorded maxima. The original test floors the
observed statistic and all simulated maxima at zero. At zero all 1,999
draws count, so p must equal one. For a positive statistic, rounded maxima
near the threshold can leave a range of possible counts. Here the range
collapses to 932. The finite-sample correction gives
`(932 + 1) / (1999 + 1) = 0.4665`.

A pass covers the checks performed. The CLI lists `skipped_checks` when
rounding limits a ratio or statistic, including sample dispersion at or
below `1e-8` or drawdown indistinguishable from zero. See `outside_scope`
for unavailable source checks and omitted evidence. The verifier does
not regenerate the original draws or confidence intervals, validate
graphics, authenticate a supplied receipt or establish data availability.

With `--input`, provide UTF-8 CSV with `date`, `Mkt_RF` and `RF`, decimal
daily returns and dates in `YYYY-MM-DD` or `YYYY/MM/DD` format. The verifier
checks the digest, column list, sample endpoints and evaluation dates,
recalculates the static allocation from pre-2017 data, reconstructs the
initial position carried from calibration and checks the observed statistics
for 21, 42, 63 and 126 sessions. `declared_reference_digest` is a comparison
of identifiers. Only `source_replayed` indicates that a CSV was provided.
The v1 generator's fixed publisher and chart text apply only to the reference
snapshot. Use `replay-test` for synthetic checks.

## The clock is part of the model

For session `t`, the volatility estimate includes returns only through the
close of `t`. The target is shifted by one full observation and becomes the
executed exposure on `t+1`. The tracked daily ledger records both
`signal_available_date` and execution `date`; the verifier rejects any row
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

## Portfolio and cost controls

- exposure is long/cash, volatility-scaled, and capped at 1.5×;
- a static 0.625× market exposure—estimated only in 2010–2016—is the primary
  risk-matched baseline;
- the unscaled market is the economic opportunity-cost baseline;
- weight changes are target-position deltas, not repeated full-size orders;
- the transparent $1 million liquidity scenario charges 0.35 bp commission,
  0.50 bp half-spread, and square-root impact against $20 billion assumed ADV;
- a separately reported 5×-cost stress preserves the result boundary;
- annualized turnover is 7.13× and modeled annual cost is 6.2 bp.

The fixed comparison is calibrated to the same ex ante target. Its realized
volatility differs from the strategy's. The simulation charges changes in
target weights, ignores weight drift and treats both benchmarks as frictionless.
Leverage is funded at RF. These assumptions limit execution and capacity claims.

## Walk-forward and selection discipline

Every calendar year from 2017 through 2025 is emitted as a fold. The primary
21-session specification is fixed; 42-, 63-, and 126-session variants are all
disclosed and evaluated together against the static risk-matched baseline.
Candidate differentials are null-centered, and every bootstrap draw uses the
same resampled dates for every candidate.

The v0.3 interval for the primary zero-hurdle ratio is stored in
[`metrics.json`](assets/market_case/metrics.json), and the full max-statistic
distribution is stored in
[`selection.json`](assets/market_case/selection.json). Nothing is promoted
because it wins a chart.

## Data lineage

![Source, clock, cost, inference, and artifact lineage](assets/market_case/data_lineage.svg)

The input is the repository's tracked daily Fama–French factor snapshot,
published by the Kenneth R. French Data Library and previously acquired through
the project's research workflow. The data manifest records:

- publisher and canonical source URL;
- exact local logical path and SHA-256;
- 3,960 rows from 2010-01-04 through 2025-09-30;
- schema, decimal-return units, availability rule, and survivorship boundary.

This study uses a published research factor, not a dynamic list of surviving
stocks. It makes no firm-level survivorship, investability, or capacity claim.
The sealed 2023–2025 CRSP confirmation set is not read.

## Reproduce and verify

```bash
python -m pip install .
python -m microalpha market-demo
python -m microalpha verify docs/assets/market_case
git diff --exit-code -- docs/assets/market_case
```

The command is offline and deterministic. It regenerates the report, daily
ledger, fold table, source manifest, selection distribution, JSON schema, SVGs,
and receipt. The current receipt SHA-256 is
`ee8fd20013c3469809c0b4054d61fa85db5eafe62de0551548c5595427bca1d1`.

To regenerate the interval plot from the checked results, run the following
from the repository root. The chart reads the summary and checks the
reference receipt. It never reads the daily returns.

```bash
python -m microalpha verify docs/assets/market_case | python scripts/plot_market_replay.py > replay.svg
cmp replay.svg docs/assets/replay_intervals.svg
```

## Machine-readable artifacts

| Artifact | Purpose |
| --- | --- |
| [`metrics.json`](assets/market_case/metrics.json) | Baselines, uncertainty, costs, and claim layers |
| [`daily.csv`](assets/market_case/daily.csv) | Decision/fill clocks, weights, costs, and returns |
| [`folds.csv`](assets/market_case/folds.csv) | Annual walk-forward outcomes |
| [`selection.json`](assets/market_case/selection.json) | Every tried lookback and corrected inference |
| [`data_manifest.json`](assets/market_case/data_manifest.json) | Source, hash, schema, dates, and boundaries |
| [`artifact_schema.json`](assets/market_case/artifact_schema.json) | Required files, keys, and columns |
| [`receipt.json`](assets/market_case/receipt.json) | Generator, input, and artifact hashes |

## Interpretation

Codex implemented and tested the independent verifier and wrote the replay
analysis. A separate Codex review found false passes for zero-threshold
p-values and altered report summaries. Regression tests cover those cases.

The released receipt and original generator remain unchanged. The replay adds
an independent check of the historical arithmetic. It cannot establish an
executable signal, capacity, future returns or point-in-time source availability.
