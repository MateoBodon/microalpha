# Python API and CLI

Run each example from the repository root with this checkout installed.
The [command examples](examples.md) use the same public entry points.
The replay commands were added after the v0.3.0 release.

## Require a market replay

Use `verify_artifact_dir(artifact_dir, *, input_path=None, require_market=False, resample_seed=None)`
from `microalpha.artifact_verify`. A program that depends on the ledger
checks should request them explicitly.

```python
from microalpha.artifact_verify import verify_artifact_dir

report = verify_artifact_dir("docs/assets/market_case", require_market=True)
assert report["verification_scope"] == "market_replay"
replay = report["replay"]
print(replay["observations"], replay["independent_decision_windows"])
print(replay["selection"]["possible_exceedances"])
print(replay["skipped_checks"], replay["outside_scope"])
```

The published ledger has 2,198 rows and 2,178 complete 21-session windows.
The stored maxima imply exactly 932 exceedances. On another report, rounding
can leave a range. Read the limits in the last line before using the result.

| `verification_scope` | What passed |
| --- | --- |
| `market_replay` | Receipt hashes and market checks including lagged exposures, costs, summary arithmetic and selection bounds |
| `receipt_hashes_only` | The files named in a generic receipt match its hashes |

The CLI equivalent of `require_market=True` is `verify DIR --require-market`.
Both reject a hash-only report. Supply a trusted factor CSV with `input_path`
or `--input` to check calibration and all four candidate statistics. A supplied
input also requires a market report. Check `replay["source_replayed"]` for
that step. Use `resample_seed=20260715` together with `input_path` to
regenerate the selection maxima and the historical interval estimates.
The returned `replay["resampling"]` reports the assumed seed, number of
ordered matches, count before rounding and interval endpoints checked.
The receipt does not identify the seed. See the
[reproduction guide](reproducibility.md) for the interpretation and
[market study](market-case.md) for the input format. No check establishes
the authenticity of the supplied receipt.

## Generate a report

`run_audit_lab` creates synthetic controls. This example checks the files
against their new receipt and discards the temporary directory on exit.

```python
from tempfile import TemporaryDirectory

from microalpha.artifact_verify import verify_artifact_dir
from microalpha.audit_lab import run_audit_lab

with TemporaryDirectory() as folder:
    result = run_audit_lab(folder, seed=20260715)
    check = verify_artifact_dir(result["artifact_dir"])
    assert check["receipt_sha256"] == result["receipt_sha256"]
    assert check["verification_scope"] == "receipt_hashes_only"
```

`microalpha.market_case.run_market_case(output_dir, *, input_path=DEFAULT_INPUT, seed=20260715)`
writes the v1 market files. Its `verification` field comes from the original
`validate_market_case_artifacts(output_dir)` checks. Call
`verify_artifact_dir` separately for the independent replay. Both generators
write directly into the directory you supply. Give each its own directory.

## Reject a late observation

Pass aligned one-dimensional timestamps in the same units. A row available
exactly at decision time passes. Missing times and later arrivals fail.

```python
from microalpha.point_in_time import PointInTimeViolation, require_point_in_time

try:
    require_point_in_time([10, 10], [10, 11], row_ids=["first", "revision"])
except PointInTimeViolation as error:
    assert error.count == 1 and error.row_ids == ("revision",)
else:
    raise AssertionError("The late revision passed")
```

## Compare two candidates against one benchmark

Each row is one date. Align the series before converting to arrays.
This small fixture illustrates the statistic and the finite-sample correction.

```python
import numpy as np

from microalpha.multiple_testing import centered_max_statistic_test

benchmark = np.array([0.002, -0.001, 0.003, 0.0, -0.002, 0.001])
difference = np.array([0.001, -0.001, 0.002, -0.001, 0.001, 0.001])
test = centered_max_statistic_test(
    np.column_stack([benchmark + difference, benchmark - difference]),
    benchmark_returns=benchmark,
    candidate_names=["plus", "minus"],
    method="stationary", block_length=2, num_bootstrap=199, seed=7,
)
assert test["best_candidate"] == "plus"
hits = sum(x >= test["observed_statistic"] for x in test["distribution"])
assert test["p_value"] == (1 + hits) / 200
```

The test subtracts the benchmark, centers each differential for resampling
and draws the same rows across columns. It tests for a positive mean
differential across the candidate set. The paired Sharpe intervals in the
market replay answer a different question.

## Run a configuration

- `microalpha.runner.run_from_config(config_path, override_artifacts_dir=None)`
  runs one configuration.
- `microalpha.walkforward.run_walk_forward(config_path, override_artifacts_dir=None, reality_check_method=None, reality_check_block_len=None)`
  runs the rolling evaluator. See the [fold boundary check](examples.md#inspect-fold-boundaries) before using its outputs.

Both accept a YAML path and return a dictionary. The output override selects
a parent directory. Pass the returned `artifacts_dir` to `report --artifact-dir`.
A fresh call reserves a new run directory. An incomplete simulation leaves
`run_invalid` set in the manifest. Keep its files for diagnosis.

The default single-run summary is `summary.md` inside that directory.
Strict daily runs also save `daily_controls.json`. It contains cash and
passive index levels for the same dates, plus the list, decision and
entry dates. Keep it with the run. The report checks its digest, panel
identity and calendar before drawing the comparison. A run with no
prior membership and later entry close cannot produce this comparison.

For `linked_independent_folds_v1` the report writes `linked_report.md`
and `linked_wealth.png`. It refuses a pooled bootstrap chart because the
saved draws come from different training windows.

| Rolling output | Meaning |
| --- | --- |
| `fold_id` | Zero-based index in the schedule |
| `opening_cash` | Amount assigned to the account before its first mark |
| `local_equity` | Current account value after fills and fees |
| `returns` | Change from opening cash or the previous local mark |
| `equity` | Linked wealth level scaled to the first account’s opening cash |
| `trades.jsonl` | Signed quantities and cash in each local account |
| `grid_returns.csv` | Training observations, with candidate, window and date identifiers |
| `bootstrap.json` | Training maxima in order, located by `draw_offset` and `draw_count` in `reality_check.json` |

In `metrics.json` for a single run, `bootstrap_nonpositive_share` gives the
fraction of resampled Sharpe ratios at or below zero. The legacy key
`bootstrap_p_value` remains for compatibility. That statistic has no
adjustment for choosing among models.

The monthly `rebalance_date` and `period_end` fields name the period.
Use `decision_at`, `prices_through` and `snapshot_date` for the strict
daily decision clock. See [Architecture](architecture.md) for sizing and
[the worked example](examples.md#inspect-fold-boundaries) for returns.
