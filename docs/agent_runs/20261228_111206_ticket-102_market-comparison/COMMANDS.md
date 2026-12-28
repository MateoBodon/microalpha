# Local checks

Run from the repository root in a Python 3.12 environment with test and
documentation dependencies installed. Web search was off for these
checks. The commands below reproduce the repository steps. The
[results](TESTS.md) describe the separate layout and arithmetic checks.

```bash
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
export PIP_NO_INDEX=1 PIP_DISABLE_PIP_VERSION_CHECK=1
unset WRDS_USERNAME WRDS_PASSWORD WRDS_DATA_ROOT WRDS_USER WRDS_PASS WRDS_PG_PASS
export PYTHONPATH="$PWD/src"
python -B -m pytest --noconftest -o addopts= -q -p no:cacheprovider tests/test_docs_links.py tests/test_market_replay.py::test_reader_replays_the_recorded_trials
python -B -m microalpha verify --help
python -B -m mkdocs build --strict --site-dir "$(mktemp -d)"
```

The local build used the MkDocs API with strict mode, an empty output
directory, isolated caches, blocked network connections and a check on
which files the documentation builder opened. The CLI command above
reproduces the build without that extra access check.
