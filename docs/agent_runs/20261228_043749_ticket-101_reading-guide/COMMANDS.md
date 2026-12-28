# Local checks

Use the checkout with its development dependencies installed. The review
used Python 3.12, one worker and no network. It disabled automatic test
plugins and the shared test logging fixture for the two isolated checks.

```bash
export PYTHONPATH="$PWD/src" PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python -m pytest --noconftest -o addopts= -q -p no:cacheprovider \
  tests/test_docs_links.py \
  tests/test_market_replay.py::test_reader_replays_the_recorded_trials
python -m microalpha verify --help
```

The review used the strict MkDocs build API with an isolated destination
and a read guard. To repeat the ordinary build with the same configuration
in a clean directory, use

```bash
python -m mkdocs build --strict --site-dir "$(mktemp -d)/site"
```

Check the emitted file list, stylesheet, search and all guide links.
When the original aggregate verifier output is available locally, the
following comparison uses that summary and the archived receipt.

```bash
python scripts/plot_market_replay.py < "${SUMMARY_JSON:?Set SUMMARY_JSON first}" | cmp docs/assets/replay_intervals.svg -
```
