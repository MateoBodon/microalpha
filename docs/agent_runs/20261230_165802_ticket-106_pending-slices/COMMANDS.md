# Reproduce the missing quote check

Run the same example in two checkouts with the development dependencies
installed. Start with [9236720](https://github.com/MateoBodon/microalpha/tree/923672062a1449af9621d112bd3c346259fc940d)
and then use this revision. The script creates two temporary stock
files and reports fill quantities and cash. The first column indicates
whether the account carries a price forward on a day with no quote.

```sh
PYTHONPATH="$PWD/src" python -B - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from microalpha.broker import SimulatedBroker
from microalpha.data import MultiCsvDataHandler
from microalpha.engine import Engine
from microalpha.events import SignalEvent
from microalpha.execution import TWAP, VWAP, ImplementationShortfall
from microalpha.portfolio import Portfolio


class BuyOnce:
    def __init__(self):
        self.sent = False

    def on_market(self, event):
        if event.symbol != "A" or self.sent:
            return []
        self.sent = True
        return [SignalEvent(event.timestamp, "A", "LONG", meta={"qty": 80})]


def trades(path, rows, model, mode):
    for stock, n, first in [("A", rows, 101), ("B", 5, 51)]:
        dates = pd.date_range("2024-01-01", periods=n)
        prices = pd.DataFrame({"close": range(first, first + n)}, index=dates)
        prices.to_csv(path / f"{stock}.csv")
    data = MultiCsvDataHandler(path, ["A", "B"], mode=mode)
    options = {"urgency": 0.5} if model is ImplementationShortfall else {}
    broker = SimulatedBroker(model(data, slices=4, commission=0.25, **options))
    account = Portfolio(data, initial_cash=50_000)
    Engine(data, BuyOnce(), account, broker).run()
    return [t["qty"] for t in account.trades], account.cash


with TemporaryDirectory() as folder:
    for mode in ("exact", "ffill"):
        for model in (TWAP, VWAP, ImplementationShortfall):
            for rows in (5, 3, 1):
                sizes, cash = trades(Path(folder), rows, model, mode)
                print(mode, model.__name__, rows, sizes, cash)
PY
```

In the TWAP row with three prices, the first price produces the
signal. Only two opportunities remain to trade. The earlier version
reports two purchases of 40 and 41,780 in cash. The corrected engine
reports two purchases of 20 and 45,890 in cash. Both versions buy
20 shares at each of the four quotes in the five-price file.

## Local checks

The [test notes](TESTS.md) describe the sparse checkout and the limits
of the comparison. These commands run from the repository root on
macOS with the development dependencies. The shell used a temporary
home, isolated caches and single-threaded numerical libraries.

```bash
export PYTHONPATH="$PWD/src" PYTHONDONTWRITEBYTECODE=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export RAYON_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MKL_NUM_THREADS=1
scratch=$(mktemp -d)
program=(src/microalpha/{broker,data,events,engine,execution,order_flow}.py)
tests=(tests/{test_quote_slices,test_rebalance_admission,test_trades_jsonl}.py)
python -m black --check --workers 1 "${program[@]}" "${tests[@]}"
python -m isort --check-only "${program[@]}" "${tests[@]}"
python -m ruff check "${program[@]}" "${tests[@]}"
python -m mypy --follow-imports=skip --cache-dir "$scratch/mypy" "${program[@]}"
python -m pytest -q -o addopts= -o log_cli=false -p no:cacheprovider \
  tests/test_{quote_slices,rebalance_admission,trades_jsonl,docs_links}.py \
  tests/test_{execution,tplus1_execution,order_flow_diagnostics,vwap_is}.py
python -m pytest -q -m 'not wrds' -o addopts= -o log_cli=false -p no:cacheprovider \
  --ignore=tests/test_data_policy.py --ignore=tests/test_artifact_verify.py \
  --ignore=tests/test_market_case.py --ignore=tests/test_factor_regression.py --tb=short
python -m mkdocs build --strict --site-dir "$scratch/site"
```

Run `python scripts/validate_run_logs.py` with the ticket list and
the corresponding run directories present. The local log check covered
this ticket. The original simulation outputs stay in place.
