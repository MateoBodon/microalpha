# Index of simulation runs

The run index ties each recorded experiment to its revision,
configuration, dataset and evaluation period. Use the full index
when comparing runs so that failures and rejected alternatives
stay visible alongside the selected result.

## Building the index

From the repository root, run `make runs-index`. The
[index builder](../scripts/build_runs_index.py) looks for
`manifest.json` one and two directories below `artifacts/`.
By default it writes `reports/summaries/runs_index.csv`, replacing
any earlier index there. Use the script's `--output` option for a
separate destination.

Rows have a stable order and the index adds no build timestamp.
A missing row can mean the manifest was absent, stored at another
depth or outside the scanned directory.

## Checking a claim

Cite the exact rows behind an evaluation and include the corresponding
index. A run must pass its integrity checks and have
`unsafe_execution` and `run_invalid` both set to false. For a
walk-forward evaluation, require recorded holdout dates and a
`holdout_metrics_path` that resolves to the actual file.

Those checks establish a minimum record for review. Check the
[research protocol](PLAN_OF_RECORD.md) and the [historical limitations](limitations.md)
before interpreting a result.
