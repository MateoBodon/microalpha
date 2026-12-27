# Reproduction

Use the ticket branch in a fresh environment. Install the source and
development dependencies with `python -m pip install -e '.[dev]'`.
The local checks used isolated tool directories and one Python 3.12 host.
The commands below use a single environment for convenience.

```bash
python -m microalpha replay-test
python -m microalpha verify docs/assets/market_case
python -m microalpha verify docs/assets/market_case --input data/factors/ff5_mom_daily.csv
python -m microalpha verify docs/assets/market_case | python scripts/plot_market_replay.py > replay.svg
cmp replay.svg docs/assets/replay_intervals.svg
python -m pytest -m 'not wrds' --cov=microalpha --cov-fail-under=75
python -m microalpha audit-demo
python -m microalpha verify docs/assets/audit_lab
python -m microalpha market-demo
git diff --exit-code -- docs/assets/audit_lab docs/assets/market_case
python scripts/check_data_policy.py
python scripts/validate_run_logs.py
ruff check .
black --check .
isort --check-only .
mkdocs build --strict
```

The checks need both the tracked sample fixtures and the original market
example. A sparse checkout missing these files cannot reproduce this run.
The four-strategy test conditions on the archived set of candidates.
