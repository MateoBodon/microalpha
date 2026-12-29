# Reproducing the checks

Run these checks from the repository root with Python 3.12 and the
development and documentation dependencies installed. The local
review used a sparse copy of the guide and its dependencies.
For the link test, the two sample directories were checked against
the repository tree and represented locally by empty directories.
The test checks for their existence only.

```bash
export PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python -B -m ruff check scripts/plot_market_replay.py
python -B -m isort --check-only scripts/plot_market_replay.py
python -B -m black --check scripts/plot_market_replay.py
python -B -m pytest --noconftest -o addopts= -q -p no:cacheprovider tests/test_docs_links.py
python -B -m mkdocs build --strict --site-dir "$(mktemp -d)"
```

## Comparing the interval chart

The two saved verification reports refer to the receipt before
the NumPy compatibility change. The local review paired each one
with that receipt in a separate directory. The following commands
reproduce the comparison in a Git checkout. Set `report` to the
path of a saved JSON report for that revision.

```bash
work=$(mktemp -d)
mkdir -p "$work/scripts" "$work/docs/assets/market_case"
cp scripts/plot_market_replay.py "$work/scripts/"
receipt=docs/assets/market_case/receipt.json
git show "35f1edc99cec34e504f743e4b66681211a7e91cb:$receipt" > "$work/$receipt"
python -B "$work/scripts/plot_market_replay.py" < "$report" > "$work/chart.svg"
cmp "$work/chart.svg" docs/assets/replay_intervals.svg
```

For a report from the current revision, use the
[verification instructions](../../reproducibility.md) and the
[script](../../../scripts/plot_market_replay.py) in the same checkout.
