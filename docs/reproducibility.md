# Reproduce a result

A file can be unchanged and still contain the wrong answer. Start with
the [source checkout](index.md#try-the-checks). Choose how far back you
can trace the result.

| Evidence you have | What the verifier can check |
| --- | --- |
| Files and a generic receipt | The bytes in each named file match its hash |
| A market ledger and its receipt | Dates, decisions, executions, costs, five return summaries, annual folds and bounds on the selection count |
| The corresponding factor CSV | Calibration, the first position and its turnover, all daily windows and four candidate scores |
| The CSV and a proposed seed | The 1,999 reported maxima in order, the count before rounding and both historical interval estimates |

## Start with one edit

```bash
python -m microalpha replay-test --details > trials.json
python scripts/build_replay_reader.py < trials.json
git diff --exit-code -- docs/assets/replay.html
```

Open [the resulting reader](assets/replay.html). The rows come from a
synthetic fixture. Each trial starts with the clean ledger. One cell changes
and the test writes a new matching receipt. The page displays what the
two Python checks actually reported. It cannot validate a new ledger.

## Check the market report

```bash
python -m microalpha verify docs/assets/market_case --require-market
```

Look for `verification_scope` equal to `market_replay`.
The verifier recognizes market receipts. A program that depends on a
market check should also request it explicitly. A generic receipt can
otherwise return `receipt_hashes_only`. A supplied CSV implies a market check.

The [ledger](assets/market_case/daily.csv) has 2,198 sessions. Its first
20 rows lack enough earlier returns to reconstruct the complete rolling
window without the original input. The remaining 2,178 windows can be
checked directly. The [manifest](assets/market_case/data_manifest.json)
gives the expected source hash, schema, dates, units and publisher.

## Rebuild the bootstrap

The checkout in the quick start omits the factor snapshot. If you have
access to those data, include `data/factors` at the end of the initial
`git sparse-checkout set` command or substitute the path to a trusted
copy below. Keep the selection fixed once you start generating output.
Changing it can remove ignored run directories. A different CSV spelling
or line ending changes its digest.

```bash
python -m microalpha verify docs/assets/market_case \
  --input data/factors/ff5_mom_daily.csv --resample-seed 20260715
```

The receipt does not record a seed. **20260715 is an explicit assumption**
from the v1 generator’s default. The replay reconstructs the four paths
from factor returns and shares one sequence of sampled dates across them.
A block starts at a uniformly sampled row. Each next day continues around
the calendar with probability 14/15, otherwise it starts a new block.
The final transition consumes randomness too.

1. For the selection test, subtract the static benchmark and center each
   candidate’s differential under the null. Each draw keeps the largest
   studentized mean, floored at zero. The verifier checks all 1,999 stored
   values to six decimal places **in order**. Swapping two unequal maxima
   preserves the p-value but fails this check.
2. Compare the unrounded maxima with the unrounded observed statistic.
   The count is 932. With one added to numerator and denominator, the
   p-value is 0.4665.
3. Use the seed plus one for a separate set of 999 resamples. Compare
   four endpoints from the historical intervals. The 95% interval for
   the original ratio against zero is [0.360070, 1.735614]. The interval
   for annualized compound return is [3.6292%, 20.3096%].

The last two intervals describe one strategy. The paired excess-Sharpe
comparison in the [market study](market-case.md) uses a separate set of
resamples, a cash benchmark and matched dates.

### When printed zero hides a positive number

The generator counts ties before rounding. A positive score smaller than
half a trillionth can display as zero. In a [synthetic test](https://github.com/MateoBodon/microalpha/blob/a6a0789eef0934224e96035e171ef1a9696f2361/tests/test_market_replay.py#L642), three returns
of +0.1% followed by three of −0.1% repeat 42 times. They cancel in exact
arithmetic. Floating-point summation in the four-column calculation left
a tiny positive score on the review host. The recorded p-value was 0.4945.
Treating the printed zero as exact would give 1.

The ordinary source check recomputes exposures independently. Even without
a seed it checks signed scores near zero using the v1 calculation order
and identifies the winning column before rounding. A report can list
four identical scores when one was larger at full precision. A source
file can settle that question. The simulated count may still be uncertain.

The seeded
check also matches the v1 parser, rolling calculation, summation order and
quantile convention. Look for `positive_threshold_printed_as_zero` in
`resampling`. Near a tie, a change of numerical environment can change
the count. The published statistic is about 0.4052 and the rounded
ledger alone puts its exceedance count at exactly 932.

A second synthetic case separates the two weights by about one
ten-billionth. At very low dispersion, a rounding error in
a daily difference can dominate the standardized score. For nonconstant
gaps with sample standard deviation at or below `1e-8`, the verifier
checks the daily gaps against the original operation order within one
binary64 epsilon in absolute return units. It checks the stored score
at its published precision. The output explicitly flags the missing
independent ratio check. Read `skipped_checks` and `outside_scope` even
when `status` is `pass`.

## Rebuild the frozen artifacts

These commands write new reports to scratch directories. Run the market
command only with the original reference input available.

```bash
python -m microalpha market-demo --out scratch/market
python -m microalpha verify scratch/market --require-market
python -m microalpha audit-demo --out scratch/audit
python -m microalpha verify scratch/audit
```

To compare the canonical files with the checked-in receipts, run

```python
import json
from pathlib import Path

for name, copy in [("market_case", "market"), ("audit_lab", "audit")]:
    saved = Path("docs/assets") / name
    new = Path("scratch") / copy
    names = set(json.loads((saved / "receipt.json").read_bytes())["artifacts"])
    for item in sorted(names | {"receipt.json"}):
        if (saved / item).read_bytes() != (new / item).read_bytes():
            raise ValueError(f"{name}/{item} differs")
    print(name, len(names) + 1, "files match")
```

Expect ten market files and five Audit Lab files. The earlier engineering
benchmark under `audit_lab` is outside the receipt. Its timing depends on
hardware and load. See [benchmarks](benchmarks.md).

## Rebuild the rolling accounts

The [reader](assets/folds.html) comes from the same public sample
configurations as the [account walkthrough](rolling-accounts.md). The
following check uses Bash and the installed checkout. The extra revision
with market orders differs in just one setting.

```bash
mkdir -p artifacts/_local
python scripts/build_fold_reader.py > artifacts/_local/latest.json
python - <<'PY'
import json
import subprocess
import sys
from pathlib import Path

result = json.loads(Path("artifacts/_local/latest.json").read_text())
for mode in ("ioc", "market"):
    run = result[mode]["run"]
    subprocess.run([
        sys.executable, "scripts/audit_sample_folds.py", run, "--mode", mode
    ], check=True)
    row = result[mode]
    assert row["checked_training_draws"] == 5600
    assert row["largest_draw_error"] < 1e-10
    print(mode, row["sessions"], row["fills"], round(row["index"], 2))
PY
```

Each mode should have 315 test observations and 130 fills. Look for
89.92 at the end of the first index and 89.22 for the second. The
intermediate 89.40 keeps quantities and dates fixed and changes only
the modeled fill prices.

Two details matter when comparing files. The panel digest normalizes
line endings before hashing the six prices, universe and costs by role.
The simulation also records a separate configuration digest. The raw
manifests include the checkout, output paths and run time, so copies
from two machines can differ. The check above uses the portable ledgers.

For a fuller challenge, install the development dependencies and run the
three test files below. The [initial checkout](index.md) includes them.

```bash
python -m pip install '.[dev]'
python -m pytest -q -o addopts= tests/test_sample_fold_audit.py tests/test_runner_flagship.py tests/test_reporting_robustness.py
```

The [test reference](https://github.com/MateoBodon/microalpha/blob/094d591108efa1d8b29e6300f601c09ab40aeaf6/tests/fold_reference.py)
regenerates the strategy decisions with a separate numerical implementation.
The first program above uses the trades the simulator actually recorded.

The single-account test also rebuilds the passive index with decimal
arithmetic. On each date after entry, divide each closing price by
its 4 February price, average the six ratios and multiply by the
opening balance. The test checks every mark. Removing the control file
or changing its contents must stop the report before it replaces any
output. The digest checks consistency within this folder. Anyone able
to replace both the manifest and the file can replace the digest too.

## Event simulations

The [run examples](examples.md) use separate configurations and output
directories. Keep the exact config, code revision, input snapshot,
cost model and random seed with each run. A repeatable run can still
have a clock or accounting error. The [timing guide](leakage-safety.md)
explains the known gaps in the historical rolling report.

Never commit licensed source rows, local credentials or private exports.
The [data policy](wrds.md) is separate from the code license.
