# Local checks for Microalpha

To inspect the historical market report, use the
[verifier](../README.md#install-the-verifier) and
[replay instructions](reproducibility.md). The steps below check
a development copy of the current source.

## Documentation and market accounting

Use a Python 3.12 environment with the development dependencies in
[pyproject.toml](../pyproject.toml) installed. The documentation test
also checks that the two historical sample directories exist. Run the
following commands from the root of a development checkout.

```bash
export PYTHONPATH="$PWD/src"
python -m microalpha verify --help
python -m microalpha.rebalance --help
python -m pytest -q tests/test_docs_links.py tests/test_rebalance.py \
  tests/test_market_replay.py::test_same_return_cannot_move_own_weight \
  tests/test_market_replay.py::test_cash_relative_scale_invariance_and_first_day_loss
python -m mkdocs build --strict --site-dir "$(mktemp -d)"
```

The timing test changes one return and checks that the day's position
is unaffected. The cash test checks that the fixed mix has the same
Sharpe over cash as the market and that opening capital counts toward
drawdown. The strict build checks the [guide configuration](../mkdocs.yml).

## Common failures

- **Unexpected command options.** Check which Python environment is
  active and which revision is installed. The package of the same name
  on PyPI belongs to another project.
- **A report fails the receipt check.** Start from an unchanged copy
  of the report. Regenerating the receipt would remove evidence of
  what changed.
- **A test cannot find historical files.** A source-only checkout
  omits archived reports and fixtures. Use the narrow checks appropriate
  to the checkout. A full suite has additional input requirements.

The [Makefile](../Makefile) includes separate targets that generate
reports, write files and access local data. Review the target and
[data permissions](wrds.md) before running one.
