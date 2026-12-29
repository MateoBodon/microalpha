# Market replay in Python<span id="read-a-market-replay-in-python"></span>

Use `verify_artifact_dir` when you need to compare individual fields or
check several reports. Pass `require_market=True` so a directory of
files with matching hashes cannot pass in place of a market report.

These examples use the [pinned verifier](index.md#install-the-verifier).
Keep all reports and source files on private storage and use only
copies you have permission to process.

## With the original report

Set `REPORT_DIR` to the directory that contains `receipt.json`.
The replay checks the receipt before reconstructing decisions and costs.

```python
import os
from microalpha.artifact_verify import verify_artifact_dir

result = verify_artifact_dir(os.environ["REPORT_DIR"], require_market=True)
replay = result["replay"]
print(result["verification_scope"])
print(replay["observations"], replay["independent_decision_windows"])
print(replay["selection"]["possible_exceedances"])
print(replay["skipped_checks"], replay["outside_scope"])
```

For the July 2026 report, the first three lines should read

```text
market_replay
2198 2178
[932, 932]
```

The last pair gives the smallest and largest numbers of bootstrap
scores that could have met or exceeded the observed score. Here
the bounds agree. The report still lacks the history for the
[first 20 decisions](reproducibility.md#with-the-original-report).
Read the final line to see which checks need additional evidence.

## With the original input alone

The generator assigns the study's source label to any input. Check
the fingerprint **before** creating a report. Set `INPUT_CSV` to the
original snapshot and choose a private temporary directory for your
environment.

```python
import hashlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from microalpha.artifact_verify import verify_artifact_dir
from microalpha.market_case import run_market_case
from microalpha.market_replay import _REFERENCE

source = Path(os.environ["INPUT_CSV"])
if hashlib.sha256(source.read_bytes()).hexdigest() != _REFERENCE:
    raise ValueError("The input differs from the study snapshot")

with TemporaryDirectory() as folder:
    run_market_case(folder, input_path=source, seed=20260715)
    result = verify_artifact_dir(
        folder, require_market=True, input_path=source, resample_seed=20260715
    )
    replay = result["replay"]
    print(replay["observations"], replay["independent_decision_windows"])
    print(replay["excess_sharpe"])
    print(replay["resampling"])
    print(replay["skipped_checks"], replay["outside_scope"])
```

`_REFERENCE` is the expected fingerprint in this revision. The
temporary directory is removed on normal exit. A matching input
supplies all 2,198 decision windows.

Compare the fields in `excess_sharpe` with the
[market study](market-case.md). The expected values, rounded to four
places, are 0.8275 for `strategy_net` and 0.7058 for both `market`
and `static_risk_matched`.

In `resampling`, expect `ordered_maxima_matched` to equal 1,999 and
`exceedances_before_rounding` to equal 932. This checks the report
you just generated. To check the archived report itself,
[supply the report and its input](reproducibility.md#with-the-report-and-its-matching-input).

## Interpreting a pass

`declared_reference_digest` tells you whether the report names the
study's fingerprint. `source_replayed` tells you whether the verifier
also read the file and checked the source calculations. A report can
name a fingerprint even if you never supply the input.

Provide `input_path` whenever you set `resample_seed`. Without a seed
the verifier skips regeneration of the selection draws and the two
original intervals. It still calculates the paired Sharpe intervals
from the recorded daily returns.

A missing receipt, changed hash or inconsistent calculation raises
`ValueError`. Check the directory, the input vintage and the first
reported discrepancy before changing anything. The
[limits of the replay](limitations.md) explain why matching file
hashes alone would miss a financial error.
