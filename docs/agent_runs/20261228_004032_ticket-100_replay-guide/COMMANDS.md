# Reproduction

Follow the [checkout and install instructions](../../index.md) in a
fresh shell. Run the [worked examples](../../examples.md) and the
[reproduction guide](../../reproducibility.md) from that checkout.
The optional historical input is needed only for the full source
comparison and regeneration of the market case.

```bash
python -m microalpha replay-test --details > trials.json
python scripts/build_replay_reader.py < trials.json
git diff --exit-code -- docs/assets/replay.html
python -m microalpha verify docs/assets/market_case --require-market
python -m microalpha verify docs/assets/market_case --require-market | python scripts/plot_market_replay.py > replay.svg
cmp replay.svg docs/assets/replay_intervals.svg
```

With the corresponding reference CSV available, use

```bash
python -m microalpha verify docs/assets/market_case \
  --input data/factors/ff5_mom_daily.csv --resample-seed 20260715
```

The developer checks below require the test dependencies and test
fixtures in a development checkout. The reader's sparse checkout omits
those files.

```bash
python -m pytest -m 'not wrds' -q -o addopts= -o log_cli=false -p no:cacheprovider -p pytest_cov.plugin --cov=microalpha --cov-report=term --cov-fail-under=75
ruff check .
python -m black --workers 1 --check .
python -m isort --check-only .
python scripts/check_data_policy.py
python scripts/validate_run_logs.py
python -m mkdocs build --strict
```

Run the timing check on the synthetic sample only. Keep the regenerated
files in scratch directories and retain the original outputs.
