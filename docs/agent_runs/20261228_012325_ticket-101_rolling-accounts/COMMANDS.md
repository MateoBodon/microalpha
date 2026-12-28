# Commands

Follow the [pinned setup](../../index.md#try-the-checks) in a new
checkout. The code revision tested here is
[094d591108efa1d8b29e6300f601c09ab40aeaf6](https://github.com/MateoBodon/microalpha/tree/094d591108efa1d8b29e6300f601c09ab40aeaf6).
Keep the initial sparse selection fixed throughout the run.

```bash
make sample
make report
make wfv
make report-wfv
python scripts/build_fold_reader.py
python -m microalpha wfv --config configs/wfv_flagship_sample_holdout.yaml --out artifacts/_local/holdout
```

The [example](../../examples.md#inspect-fold-boundaries) reconstructs the
index from the CSV. The [reproduction guide](../../reproducibility.md#rebuild-the-rolling-accounts)
replays both accounts and reruns the focused tests. For one saved run,
pass the printed `ioc` or `market` run directory as the positional
argument to `scripts/audit_sample_folds.py` and use the matching `--mode`.

The wider test and documentation gates below need the corresponding
repository fixtures and development dependencies. A sparse install with
just the example directories omits some of those fixtures.

```bash
python -m pytest -q -o addopts= -m "not wrds" --cov=microalpha --cov-report=term --cov-fail-under=75
ruff check .
python -m black --check .
python -m isort --check-only .
python scripts/check_data_policy.py
python scripts/validate_run_logs.py
python -m mkdocs build --strict
```
