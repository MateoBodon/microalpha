# Checking the trading schedules

## Using the annual returns

Download the CSV from the [yearly comparison](https://mateobodon.github.io/microalpha/timing/#returns-for-each-part-of-the-backtest).
Run the [short calculation](../../reproducibility.md#trading-costs-and-timing)
in the same directory. It compares the schedules with all years included,
without 2017 and without 2020. It needs only Python and the CSV.

## Using the July report

[Install the source](../../../README.md#install-the-verifier). With a
permitted local copy of the report, set `REPORT_DIR` to its directory.

```bash
python -m microalpha verify "${REPORT_DIR:?Set REPORT_DIR first}" --require-market
python -m microalpha.rebalance "$REPORT_DIR" > comparison.json
python - <<'PY'
import json
from pathlib import Path

data = json.loads(Path("comparison.json").read_text())
for case in ("recorded", "after_drift"):
    row = data[case]
    print(case, row["daily"]["drawdown"], row["fixed"]["drawdown"])

later = data["timing"]["fresh_start"]
print(later["from"], later["sessions"])
for name in ("daily", "delayed", "no_borrowing", "fixed"):
    print(name, format(later[name]["compound_return"], ".2%"))
PY
```

The first command checks the report. The second uses the recorded
positions to calculate trading costs and returns. The code above
reads the [result](RESULTS.md) for the later start directly from the
output. Keep all daily inputs local.

## Development checks

Run these commands in a development checkout with the test and
documentation dependencies installed.

```bash
export PYTHONPATH="$PWD/src"
python -m pytest -q tests/test_rebalance.py tests/test_market_replay.py tests/test_docs_links.py
python -m pytest -q tests/test_cli_help.py tests/test_cli_info.py tests/test_linked_report.py \
  tests/test_wrds_summary_render.py tests/test_spa_regression_keyerror.py
python -m mkdocs build --strict --site-dir "$(mktemp -d)"
python scripts/validate_run_logs.py
```

The [test notes](TESTS.md) distinguish the local checkout from the
full repository checks.
