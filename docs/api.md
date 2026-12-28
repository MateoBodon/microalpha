# Read a market replay in Python

Use the [pinned verifier](index.md#install-the-verifier) with local files
you have permission to process. The examples print aggregate results.
Keep the source and generated files private.

## With the original report

Set `REPORT_DIR` to the folder holding the complete historical report.
The function checks its receipt before reconstructing the decisions and
accounting. A generic file receipt cannot pass with `require_market=True`.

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

For the historical report, expect `market_replay`, then `2198 2178` and
`[932, 932]`. The two count bounds agree at the available precision.
Check the last line for claims that need the original input.

## With the original input alone

The original generator gives its files fixed source labels. Use the exact
snapshot associated with the study. Passing different bytes would give
those labels the wrong meaning. Set `INPUT_CSV` to an authorized local
copy and allow the program to create temporary files on a private drive.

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

`_REFERENCE` is the input fingerprint in this specific revision.
The temporary directory is removed on normal exit. The rebuilt report
should support all 2,198 decisions. Compare `strategy_net`, `market`
and `static_risk_matched` with the [Sharpe row](market-case.md).
The expected rounded ratios are 0.8275, 0.7058 and 0.7058.

`ordered_maxima_matched` should be 1,999 and `exceedances_before_rounding`
should be 932. These checks use a report you just generated. To compare
against the archived file itself, [supply both inputs](reproducibility.md#with-the-report-and-its-matching-input).

## Interpreting a pass

`declared_reference_digest` compares the declaration in a report with the
known fingerprint. `source_replayed` tells you whether the verifier also
read and checked the source bytes. A report can make the first statement
without supplying the file.

`resample_seed` requires `input_path`. Omitting the seed skips regeneration
of the four-lookback test and the two legacy intervals. The replay still
computes the paired cash-adjusted intervals from the daily observations.
Read the [evidence limits](limitations.md) before interpreting any result.
