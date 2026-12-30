# Replaying the market study<span id="check-the-market-study"></span>

The numbers in the [comparison table](market-case.md) are enough
to check how the benchmark changes the result. To check the recorded weights and
modeled costs, use the original report. To check the first
position, you also need the history before January 2017.

## With the displayed results alone

Subtract each benchmark's annual compound return from the daily
rule's return. Subtract its drawdown magnitude in the opposite order
so that a smaller loss for the daily rule gives a positive difference.

```bash
python3 - <<'PY'
daily_return, daily_loss = 11.77, 15.31
for name, annual, loss in (("Fixed", 10.67, 22.38), ("Market", 15.14, 34.22)):
    print(name, f"{daily_return - annual:+.2f}", f"{loss - daily_loss:+.2f}")
PY
```

| Benchmark | Annual return gap | Reduction in worst loss |
| --- | ---: | ---: |
| Fixed mix | +1.10 points | +7.07 points |
| US market | −3.37 points | +18.91 points |

All four differences are in percentage points. They use rounded
figures and each portfolio's own peak.

A loss of 34.22% leaves 65.78% of peak wealth. The gain required to
recover is the loss divided by the wealth left, `34.22 / 65.78`.
Applying the same calculation to all three portfolios gives **18.08%**
for the daily rule, **28.83%** for the fixed mix and **52.02%** for
the market. Measuring how long recovery took requires the daily paths.

## Trading costs and timing

The [yearly comparison](https://mateobodon.github.io/microalpha/timing/#returns-for-each-part-of-the-backtest) uses nine rows of compound returns.
The downloadable CSV gives the returns as fractions and the session
count for each period. It includes all years, even when one is
excluded on screen.

For a check with only those nine rows, save the CSV beside the script
and run this with Python 3.12. The calculation compounds each portfolio
separately and annualizes over the included sessions. It never averages
the yearly percentage differences.

```python
import csv
from math import prod

with open("microalpha-2017-01-04-to-2025-09-30.csv") as f:
    periods = list(csv.DictReader(f))

for skip in (None, "2017", "2020"):
    rows = [r for r in periods if r["year"] != skip]
    n = sum(int(r["sessions"]) for r in rows)

    def annual(field):
        growth = prod(1 + float(r[field]) for r in rows)
        return 100 * (growth ** (252 / n) - 1)

    base = annual("fixed_mix")
    for field in ("next_session", "two_sessions_after_signal"):
        print(skip or "all", field, round(annual(field) - base, 2))
```

With all years included, the annualized gaps are +1.04 and +0.53
percentage points. Without 2017 they are −0.55 and −1.11.
The chart removes the returns for the chosen dates while preserving
the positions and charges on the other dates.

### From the daily report

[Install the current source](index.md#install-the-verifier).
With an authorized local copy of the July report, point `REPORT_DIR`
to its directory. This command reads the receipt, daily ledger
and metrics. It prints aggregate results only.

```bash
python -m microalpha.rebalance "${REPORT_DIR:?Set REPORT_DIR first}"
```

The [calculation](https://github.com/MateoBodon/microalpha/blob/main/src/microalpha/rebalance.py)
recognizes two receipts for this report. A revision to the generator’s
check for missing or infinite values changed the recorded source
fingerprint. All nine report files are identical. The command
identifies the receipt it read and checks the metrics and daily
ledger against it. It uses the recorded weights,
market and cash returns. It does not refit the signal. The fixed
weight is 0.625002 in the report. Moving it half a unit in its last
decimal place in either direction leaves the displayed results unchanged.

Each account starts in cash and pays for its first purchase. The
stock weight after a trade must be a fraction of what is left after
paying the fee. Let `b` be the stock weight just before trading, `w`
the target and `q` the absolute stock trade per dollar of opening wealth.
If `c(q)` is the [cost](market-case.md#who-pays-for-trading) as a fraction
of that wealth, the trade must satisfy

```text
q = |w × (1 − c(q)) − b|
```

The calculation starts with no fee, updates the trade and fee together
and checks that they agree. The stock earns the market return.
The balance earns the cash return or pays it on borrowing, plus any
funding premium. After the close, divide the stock value by the
new total value to find the next starting weight. There is no final
liquidation. This follows the [self-financing constraint in section 2.5
of Boyd and colleagues](https://web.stanford.edu/~boyd/papers/pdf/cvx_portfolio.pdf).

The [cost comparison](market-case.md#trading-after-a-price-move) uses
a fixed $1 million reference size for impact. The output also reports
the results with size tied to current wealth, with no charge for
entering the initial positions, with five times the trading costs,
and with borrowing premiums of 100 and 300 basis points per year.
The premium applies only to amounts borrowed and uses 252 sessions
per year.

### Comparing schedules

The timing check begins one session later so that both schedules
have a recorded target. It starts each account in cash again on that
date. The `timing` section contains the returns by period and a separate
`fresh_start` result with a new opening trade at the close preceding
the first return of 2018.
For the first year, `opening_year` reports stock exposure and the
effect of limiting the rule to the cash available.

The intervals for the annual return gaps use the [same resampling method](#sharpe-over-cash-for-the-21-session-rule)
as the Sharpe comparison, applied to the shorter common history.
Each draw compounds the three realized paths over the same sampled
dates. Each return keeps its original position. The exercise does not repeat the
search for a strategy.

## With the original report

[Install the verifier](index.md#install-the-verifier) and set
`REPORT_DIR` to the directory holding your complete v1 report,
including `receipt.json`. Use only files you have permission to
process and keep them outside the source tree.

```bash
python -m microalpha verify "${REPORT_DIR:?Set REPORT_DIR first}" --require-market
```

The expected `verification_scope` is `market_replay`. The [receipt check](audit-lab.md)
compares file hashes. Requiring a market replay also checks dates,
weights, individual costs, five performance summaries and nine calendar
periods, including the partial year in 2025.

The first 20 rows lack enough history to estimate 21-session
volatility from the report alone. Applying the weight one session
later requires another row. The turnover calculation needs two
consecutive positions.

| Independent check | Report alone | With source |
| --- | ---: | ---: |
| Daily observations | 2,198 | 2,198 |
| Rolling decisions | 2,178 | 2,198 |
| Positions for the next session | 2,177 | 2,198 |
| Changes in position | 2,176 | 2,198 |

These counts describe which calculations can be reconstructed from
the supplied history. They do not count statistically independent trials.

## With the report and its matching input

Set `INPUT_CSV` to the original factor snapshot. The verifier compares
its bytes with the digest recorded in the report. Even a change in row
order or line endings can break the match. Preserve the entire UTF-8
file. It includes `date`, `Mkt_RF` and `RF` with returns in decimal
units.

```bash
python -m microalpha verify "${REPORT_DIR:?Set REPORT_DIR first}" --require-market \
  --input "${INPUT_CSV:?Set INPUT_CSV first}" --resample-seed 20260715
```

For this study, `source_replayed` and `declared_reference_digest`
inside `replay` should both be true. The original source covers the
2010–16 calibration, the position carried into January 2017 and all
four candidate rules.

The receipt omits the original seed. Using the generator's default,
**20260715**, reproduces all 1,999 selection maxima in order. Of these,
932 met or exceeded the observed score. Agreement shows that this seed
works. It cannot recover the original choice with certainty.

The generator uses the seed plus one for 999 additional draws. The
replay checks all four endpoints of the original intervals for the
daily rule's annual compound return and total-return ratio. These
intervals concern the daily rule alone.

If you have the input alone, [rebuild a temporary report](api.md#with-the-original-input-alone).
You can compare that calculation with the published figures, but
you cannot verify the contents of a missing file.

<a id="two-different-questions"></a>

## Sharpe intervals and the four-rule test

### Sharpe over cash for the 21-session rule

The [paired intervals](market-case.md#how-uncertain-is-the-difference)
measure uncertainty in a difference between Sharpe ratios. They keep
the 21-session rule fixed. A stationary bootstrap samples blocks from
the three realized return series, using the same dates for all three.
This keeps the portfolios exposed to the same market shocks.

Each draw starts at a random session. Continue to the next session,
wrapping around at the end, or restart at random with probability
`1 / mean block length`. For each block setting of 5, 15 and 60
sessions, take the 2.5th and 97.5th percentiles of 1,024 differences
in Sharpe. The replay seeds each stream with
`[20260715, mean block length]`.

### Mean daily return across four rules

The July report also compared 21, 42, 63 and 126 sessions against the
fixed mix. Each day's difference is the rule's return after modeled
costs minus the fixed mix's return. Divide the mean difference by its
sample standard deviation and multiply by the square root of the
sample size.

The 21-session rule had the highest score, **0.405**. To judge that
score against the full set of choices, subtract each rule's mean
difference before resampling. Use common dates across the four rules
and blocks averaging 15 sessions. For each draw, recompute the four
scores and keep the largest, with a floor of zero.

Add one to both the exceedance count and the number of draws. The
adjusted p-value is `(932 + 1) / (1999 + 1) = 0.4665`.
This adjustment covers the four specified rules. It cannot account
for other choices a researcher might have tried.

The generator counts ties before rounding. A printed zero can hide
a small positive score. If the report permits several exceedance
counts, the verifier returns bounds. Check `skipped_checks` and
`outside_scope` even after a pass.

<a id="rebuild-the-rolling-accounts"></a>

The separate [rolling simulator](architecture.md) restarts its accounts.
Its training draws belong to individual windows and cannot be pooled
to repeat either test above.
