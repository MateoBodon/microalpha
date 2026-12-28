# Examples

Run these commands from the repository root with this checkout installed
in a fresh Python 3.10–3.13 environment. They use the published report
and synthetic fixtures. Generated examples go under `scratch/`.

## Challenge the verifier

```bash
python -m microalpha replay-test
python -m microalpha verify docs/assets/market_case --require-market
```

The first command generates a clean ledger, then alters one field at a
time and updates the file hash. Look for 16 rejections by the replay
and zero by the original validator. The second command checks the
published ledger. Look for `verification_scope` equal to `market_replay`.
Without a source CSV, `source_replayed` is false.

## Generate a synthetic receipt

```bash
python -m microalpha audit-demo --out scratch/audit
python -m microalpha verify scratch/audit
```

[Audit Lab](audit-lab.md) writes directly into `scratch/audit`. Its
verification scope is `receipt_hashes_only`. To inspect the experiments,
read the results from `audit-demo`. The hash check alone cannot tell
whether the experiment used the right decision time.

## Run the sample portfolio

The sample uses six synthetic symbols. This Bash example saves the run
metadata, extracts the exact output directory and renders the report there.

```bash
mkdir -p scratch
python -m microalpha run --config configs/flagship_sample.yaml \
  --out scratch/runs > scratch/run.json
run_dir=$(python -c 'import json, sys; print(json.load(sys.stdin)["artifacts_dir"])' < scratch/run.json)
python -m microalpha report --artifact-dir "$run_dir" \
  --summary-out "$run_dir/summary.md"
```

Open `summary.md` in the directory printed by `report`. Compare a fill in
`trades.jsonl` with the balance in `equity_curve.csv`. The accounting
check lives in `integrity.json`. Each `run` creates a new child directory,
so a second run preserves the first. The small `scratch/run.json` file
points to the latest one.

## Inspect fold boundaries

Use this walk-forward example to diagnose how the evaluator joins folds.
It chooses parameters on each training window and starts each test with
fresh cash. The aggregate return series can include jumps caused by those
resets. Avoid using it to judge performance.

```bash
mkdir -p scratch
python -m microalpha wfv --config configs/wfv_flagship_sample.yaml \
  --out scratch/rolling > scratch/rolling.json
python - <<'PY'
import json
from pathlib import Path

import pandas as pd

run = json.loads(Path("scratch/rolling.json").read_text())
folds = run["folds"]
equity = pd.read_csv(Path(run["artifacts_dir"]) / "equity_curve.csv")
dates = pd.to_datetime(equity["timestamp"], unit="ns")
for left, right in zip(folds, folds[1:]):
    if left["test_end"] == right["test_start"]:
        boundary = pd.Timestamp(right["test_start"])
        pair = equity.loc[dates >= boundary, "equity"].iloc[:2]
        print(boundary.date(), pair.round(2).tolist())
PY
```

The first pair of test windows shares September 11, 2020. The printed
balances show the retained close on that date and the next observation
after the restart. The second balance returns to 1,000,000. This check
concerns the rolling evaluator. The [market ledger](market-case.md) uses
one continuous strategy history with annual summaries.
