# Local checks

The checks used Python 3.12 and a sparse source tree with the
documentation and market replay tests. The following commands run
from the repository root with the test and documentation dependencies
installed.

```bash
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
export PIP_NO_INDEX=1 PIP_DISABLE_PIP_VERSION_CHECK=1
unset WRDS_USERNAME WRDS_PASSWORD WRDS_DATA_ROOT WRDS_USER WRDS_PASS WRDS_PG_PASS
export PYTHONPATH="$PWD/src"
python -B -m pytest --noconftest -o addopts= -q -p no:cacheprovider tests/test_docs_links.py tests/test_market_replay.py
python -B -m microalpha verify --help
python -B -m mkdocs build --strict --site-dir "$(mktemp -d)"
python -B -m pytest --noconftest -o addopts= -q -p no:cacheprovider tests/test_docs_links.py tests/test_market_replay.py::test_same_return_cannot_move_own_weight tests/test_market_replay.py::test_cash_relative_scale_invariance_and_first_day_loss
```

The local build called the MkDocs API in strict mode with an additional
file allowlist and network guard. The command above reproduces the
guide without that guard. The [checks](TESTS.md) also covered the
verifier revision pinned in the guide, the two arithmetic examples,
the interval plot and the rendered pages. No web search or provider
request was needed for the calculations.

## Checking the loader with NumPy 2.6

```bash
mypy --follow-imports=skip src/microalpha/{audit_lab,market_case,artifact_verify,multiple_testing,engine,execution,reporting/factors}.py
pytest -q tests/test_factor_input.py
black --check src/microalpha/market_case.py tests/test_factor_input.py
ruff check src/microalpha/market_case.py tests/test_factor_input.py
```

The comparison ran `run_market_case` with the same input from
`replay_challenge.synthetic_factors` in each revision. Compare
each artifact byte for byte, then inspect the generator hashes
in the two receipts.
