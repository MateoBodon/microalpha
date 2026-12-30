# Reproduce the date check

Use the development dependencies from this repository. The local checks
used Python 3.12.2 on macOS and a separate working tree at
[6b159b7](https://github.com/MateoBodon/microalpha/tree/6b159b7ff4a1a83806ec9672561c03c749eb8b01).
The test processes used local files. No web search, data download or
credentials were needed. GitHub supplied the public source files.

## Compare two histories

Run this from each checkout. It writes four rows in a temporary
directory and asks for the two most recent prices on January 2.
Only the January 4 price varies between trials of each file order.

```sh
PYTHONPATH="$PWD/src" python -B - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
from microalpha.data import CsvDataHandler
import pandas as pd

with TemporaryDirectory() as directory:
    when = pd.Timestamp("2025-01-02").value
    for fourth in (90, 110):
        quotes = [
            "2025-01-01,101", "2025-01-02,102",
            "2025-01-03,103", f"2025-01-04,{fourth}",
        ]
        for order in ((1, 3, 4, 2), (1, 2, 3, 4)):
            rows = ["time,close"] + [quotes[i - 1] for i in order]
            Path(directory, "A.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
            try:
                feed = CsvDataHandler(Path(directory), "A")
            except ValueError as error:
                assert "strictly increasing" in str(error)
                print(order, fourth, "rejected before replay")
                continue
            print(order, fourth, feed.get_recent_prices("A", when, 2))
PY
```

For rows in date order, both checkouts return `[101.0, 102.0]`.
For rows in order 1, 3, 4, 2, the older checkout returns
`[90.0, 102.0]` or `[110.0, 102.0]`. The new one rejects both files.

## Development checks

The commands below use the repository root and an existing development
environment. The temporary directories keep caches and built documentation
outside the source. The local runner used single-threaded math libraries,
a clean home directory, no licensed inputs and no additional pytest plugins.

```bash
export PYTHONPATH="$PWD/src" PYTHONDONTWRITEBYTECODE=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export RAYON_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MKL_NUM_THREADS=1
scratch=$(mktemp -d)
python -m pytest --noconftest -o addopts= -q -p no:cacheprovider tests/test_csv_ordering.py
files=(src/microalpha/data.py tests/test_csv_ordering.py)
python -m ruff check "${files[@]}"
python -m black --check --workers 1 "${files[@]}"
python -m isort --check-only "${files[@]}"
python -m mypy --follow-imports=skip --cache-dir "$scratch/mypy" src/microalpha/data.py
python -m pytest -q -m 'not wrds' -o addopts= -o log_cli=false -p no:cacheprovider \
--ignore=tests/test_data_policy.py --ignore=tests/test_artifact_verify.py --ignore=tests/test_market_case.py --ignore=tests/test_factor_regression.py --tb=short
python -m pytest -q -m 'not wrds' -o addopts= -o log_cli=false -p no:cacheprovider --tb=short \
  tests/test_gpt_bundle_dirty.py tests/test_market_replay.py::test_reader_replays_the_recorded_trials \
  tests/test_sample_fold_audit.py
python -m pytest --noconftest -o addopts= -o log_cli=false -q -p no:cacheprovider \
  tests/test_{csv_ordering,data,price_lookup,multiasset_data_handler,strict_daily_panel,time_ordering,docs_links}.py
python -m pytest -q -m 'not wrds' -o addopts= -o log_cli=false -p no:cacheprovider --tb=short \
  tests/test_sample_fold_audit.py::test_reader_uses_the_audited_accounts_only
python -m pytest -o addopts= -q -p no:cacheprovider tests/test_docs_links.py
python -m mkdocs build --strict --site-dir "$scratch/site"
```

The [test record](TESTS.md) distinguishes the initial failure, the four
files added to the sparse checkout for reruns and the scope of the
hosted checks.
