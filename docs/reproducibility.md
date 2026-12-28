# Check the market study

The original study dates to 15 July 2026. The first check needs only
Python. To examine a report or source file,
[install the later verifier](index.md#install-the-verifier).
Keep local reports and factor files outside the source tree. Use
only copies you have permission to process. The code license does
not settle data rights.

## With the displayed results alone

The [market table](market-case.md) lets you check how much the answer
depends on the benchmark. Subtract the market and fixed columns from
the target column.

```bash
python3 - <<'PY'
for name, loss, annual in (("Market", -34.22, 15.14), ("Fixed", -22.38, 10.67)):
    print(name, f"{-15.31 - loss:+.2f}", f"{11.77 - annual:+.2f}")
PY
```

| Benchmark | Reduction in worst loss | Annual return difference |
| --- | ---: | ---: |
| Market | +18.91 points | −3.37 points |
| Fixed | +7.07 points | +1.10 points |

These differences use rounded percentages. The market's worst loss
left 65.78% of peak wealth. Dividing the loss by the amount left,
`34.22 / 65.78`, gives the gain required to recover, about 52.02%.
The same calculation gives 18.08% for the target and 28.83% for the
fixed weight. Reconstructing the paths takes daily records.

## With the original report

Set `REPORT_DIR` to the directory containing your authorized copy of
the complete v1 market report, including its receipt. In the environment
where you installed Microalpha, run

```bash
python -m microalpha verify "${REPORT_DIR:?Set REPORT_DIR first}" --require-market
```

Look for `verification_scope` equal to `market_replay`. A generic
receipt only checks bytes against a list of hashes. Requiring the
market format also checks the chronology, return arithmetic, individual
costs, five performance summaries and nine annual periods.

In the historical report, `replay.observations` is 2,198.
The records alone contain 2,178 complete rolling decisions, 2,177
lagged positions and 2,176 consecutive pairs of positions for checking
turnover. The first 20 decisions need earlier history.

## With the report and its matching input

Set `INPUT_CSV` to your authorized copy of the original factor snapshot.
The verifier compares its bytes with the report's recorded digest. A
newer vintage, changed row order or different line endings can prevent
a match. The UTF-8 file includes `date`, `Mkt_RF` and `RF` with daily
returns in decimal units. Preserve the full original schema.

```bash
python -m microalpha verify "${REPORT_DIR:?Set REPORT_DIR first}" --require-market \
  --input "${INPUT_CSV:?Set INPUT_CSV first}" --resample-seed 20260715
```

Check `source_replayed` and `declared_reference_digest` inside `replay`.
Both should be true for this study. The original input supplies the
2010–16 calibration, the position carried into January 2017, the full
history for every decision and the scores for four lookbacks.

The receipt omitted the random seed. The command tests **20260715**,
the generator's default. For this snapshot the replay matches 1,999
selection maxima in order and counts 932 at least as large as the
observed statistic. Matching those numbers shows that the assumed
seed works. The original choice remains unknown.

The replay also uses 999 separate draws with the seed plus one to check
four historical endpoints. These are the intervals for annual compound
return and the old total-return ratio. They concern the target alone.

If you have only the original input, the [Python reference](api.md#with-the-original-input-alone)
shows how to rebuild a report temporarily. That tests a new calculation
against the published figures. It cannot verify a missing historical file.

## Two different questions

**Did the 21-session rule have a higher Sharpe over cash?** Resample the
three realized return series together. Each draw starts on a random date.
Continue to the next session, wrapping around at the end, or restart at a
random date with probability `1 / mean block length`. Using the same dates
keeps the portfolios exposed to the same market shocks.

For each of 5, 15 and 60 sessions, take the 2.5th and 97.5th percentiles
of 1,024 differences in Sharpe. The replay seeds each stream with
`[20260715, mean block length]`. It leaves the trading rules fixed.
The [intervals](market-case.md#how-uncertain-is-the-difference) describe
this sample and do not account for choosing the rule.

**Did any of four lookbacks beat fixed exposure in average daily return?**
Compare 21, 42, 63 and 126 sessions with the fixed portfolio after
modeled costs. For each rule, divide the mean daily return difference
by its sample standard deviation and multiply by the square root of the
sample size. Keep the largest score, with a floor of zero.

Subtract each series' mean difference before resampling to impose the
null. Use common dates across rules and blocks averaging 15 sessions.
Repeat the maximum calculation on each draw. Adding one to the count
of draws at or above the observed score and one to the total gives
`(932 + 1) / (1999 + 1) = 0.4665`. This test accounts for these four
lookbacks. It does not cover other choices a researcher might have tried.

The original comparison counted ties before rounding. Printed values
can hide small positive scores or ties. When the report alone leaves
several counts possible, the verifier returns bounds. Read
`skipped_checks` and `outside_scope` even when the result says `pass`.
