# microalpha

[Historical release](https://github.com/MateoBodon/microalpha/releases/tag/v0.3.0) · [Replay method](docs/market-case.md) · [Event model](docs/architecture.md) · [MIT license](LICENSE)

**Can a backtest be wrong even when every file matches its hash?**

A simulation can charge the wrong commission, write a report and hash that
report perfectly. Microalpha checks what the trades should have cost.
In a synthetic test the original verifier accepted all 16 altered ledgers
after their hashes were recomputed. The new replay rejects all 16 and
accepts the clean ledger.

## Try the replay

Use Python 3.10–3.13 in a fresh environment. These commands check out
the review branch. The published v0.3.0 package predates the replay.

```bash
git clone https://github.com/MateoBodon/microalpha.git
cd microalpha
git switch feat/ticket-100-market-audit
python -m pip install .
python -m microalpha replay-test
python -m microalpha verify docs/assets/market_case
```

The first check creates synthetic factors in a temporary directory. The second reads the published report offline. It checks lagged
exposure, the cost scenario, five return summaries and nine annual folds.
It checks the reported p-value against stored bootstrap maxima and computes
Sharpe using the same daily cash rate for all three comparison series.
See `skipped_checks` and `outside_scope` in the output for limits.

## What changes after subtracting cash?

The strategy cut the worst drawdown from 34.22% to 15.31%. It also earned
less than the unscaled market. A fair comparison needs to account for the
cash that earned interest while the strategy held less market exposure.

The table covers January 2017 to September 2025. Target is net of costs.
Static holds a constant fraction of the US market and the rest in cash.

| Measure | Target | Market | Static |
| --- | ---: | ---: | ---: |
| Annualized return | 11.77% | 15.14% | 10.67% |
| Annualized volatility | 11.37% | 19.25% | 12.03% |
| Total return ratio | 1.04 | 0.83 | 0.90 |
| **Excess Sharpe** | **0.83** | **0.71** | **0.71** |
| Maximum drawdown | −15.31% | −34.22% | −22.38% |

The static allocation scales the market's excess return by a positive
constant, so its excess Sharpe must equal the market's. The net strategy
scored 0.12 higher, with a paired 95% bootstrap interval of −0.24 to +0.48.
Its drawdown was smaller and its return trailed the market. The original
four-lookback test of mean differential return gave `p=0.4665`.
**This retrospective sample does not establish alpha.**
[Read the replay and its limits](docs/market-case.md).

![The strategy’s excess Sharpe exceeds the market by 0.122. Paired 95% intervals at 5, 15 and 60 sessions all straddle zero.](docs/assets/replay_intervals.svg)

Codex implemented this replay and its tests, performed the independent
challenge, and wrote the accompanying analysis. The original generator
and market receipt are unchanged.

### The original return paths

The archived chart uses the original return series. Its historical ratio
uses total returns. The comparison above uses daily excess returns.

![Out-of-sample equity and drawdown against market and risk-matched baselines](docs/assets/market_case/equity_drawdown.svg)

## Four mistakes that can make a backtest look better

![Four paired Audit Lab results: leaky versus point-in-time data, same-tick versus queued execution, gross versus costed returns, and naive versus corrected selection](docs/assets/audit_lab/audit_lab.svg)

```bash
python -m microalpha audit-demo
python -m microalpha verify docs/assets/audit_lab
```

Audit Lab uses no network, provider, licensed data, or hidden holdout. It
recreates the tracked correctness evidence under `docs/assets/audit_lab/`.

| Failure injected into the synthetic fixture | Naive result | Audited result | What stopped it |
| --- | ---: | ---: | --- |
| Revised value used before availability | Sharpe `+20.53` | `−0.17` | 756 unavailable rows blocked |
| Same-tick signal and fill | Sharpe `+21.89` | `+0.17` | Fill queued until the t+1 market event |
| Costs omitted from a planted control | Sharpe `+0.57` | `−0.68` | Commission, spread, impact, and borrow reconciled |
| Best of 128 noise models | Sharpe `+1.38` | OOS `−1.28` | Walk-forward split; max-stat `p=0.601` |

A separate fixture includes a deliberately planted effect. The test picks it
up at `p=0.001`. Together the fixtures check that the test can detect a
known signal and reject a lucky draw. All four examples are synthetic.

Canonical receipt SHA-256:
`6e36c2397696d7e9eecbd058cbfc1ba522c8ffba7e5798224de86b20457b6575`.
The [receipt](docs/assets/audit_lab/receipt.json) binds the input fixture,
generator version and source, and every JSON, CSV, and SVG artifact by hash.

In the archived Apple arm64 benchmark, Audit Lab completed in a median
`1.3745 s` across five runs and the no-op event loop processed `1,464,231`
events/s. These are host-dependent engineering baselines, documented in the
[benchmark receipt](docs/assets/audit_lab/benchmark.json), not correctness or
performance promises.

## How an order reaches the ledger

![Audit lineage from synthetic oracle through availability gate, event queue, cost ledger, and SHA-256 receipt](docs/assets/audit_lab/data_lineage.svg)

- **Point-in-time discipline** — `require_point_in_time` fails closed on
  `available_at > decision_at` and reports exact violating row IDs and counts;
  the Market Risk Case manifest retains publisher, source URL, content hash,
  date range, units, and availability rules.
- **Event-time execution** — orders become planned execution slices; future
  fills cannot change cash, positions, turnover, P&L, or logs before their
  market event is processed.
- **Configurable execution costs** — commission, spread, slippage/impact,
  borrow, turnover, exposure, and capacity controls. These are simulation
  models, not claims of venue calibration.
- **Walk-forward evaluation** — parameter selection is isolated from test and
  holdout windows, with fold-level manifests and artifacts.
- **Selection control** — candidate-minus-benchmark returns are null-centered
  and synchronously resampled for a max-statistic test that preserves
  cross-model dependence.
- **Artifact provenance** — generator source, version, seed, schema, inputs,
  and canonical outputs are hash-bound. The Audit Lab excludes clocks, hosts,
  and absolute paths, so clean directories reproduce identical bytes.

Audit Lab uses transparent NumPy oracle constructions so each injected failure
has known ground truth. Production event scheduling is exercised separately by
the [future-fill regression test](tests/test_tplus1_execution.py); the shared
max-statistic implementation is covered by
[selection-control tests](tests/test_multiple_testing.py).

## Architecture

```mermaid
flowchart LR
    A["Point-in-time data<br/>availability + lineage"] --> B["Strategy<br/>signal at event t"]
    B --> C["Portfolio + risk<br/>sizing and constraints"]
    C --> D["Execution plan<br/>queued slices"]
    D --> E["Broker fill<br/>only when event arrives"]
    E --> F["Cost + P&L ledger<br/>exact reconciliation"]
    F --> G["Walk-forward evidence<br/>benchmark + max statistic"]
    G --> H["Artifact receipt<br/>schemas + SHA-256"]
```

Data access, signal formation, portfolio construction, execution, inference,
and claim gating remain separate so each timing assumption has a testable
boundary. See the [architecture guide](docs/architecture.md) and
[Audit Lab methodology](docs/audit-lab.md).

## CLI and Python API

| Command | Purpose |
| --- | --- |
| `microalpha market-demo` | Rebuild the real-data market-risk report and receipt |
| `microalpha audit-demo` | Rebuild the deterministic correctness fixture and receipt |
| `microalpha replay-test` | Run the clean fixture and 16 independently rehashed faults |
| `microalpha verify <artifact-dir> [--input <csv>]` | Check receipts and replay market ledger semantics. Add a trusted input to include calibration. |
| `microalpha --version` | Print the installed distribution version |
| `microalpha run --config <yaml> --out <dir>` | Run one event-driven simulation |
| `microalpha wfv --config <yaml> --out <dir>` | Run walk-forward selection and evaluation |
| `microalpha report --artifact-dir <run>` | Render a report from an existing artifact set |
| `microalpha info` | Print environment and package metadata as JSON |

The same demo is available as a Python API:

```python
from microalpha.audit_lab import run_audit_lab

result = run_audit_lab("my-audit-evidence")
print(result["receipt_sha256"])
```

Core extension points cover strategies, data handlers, portfolio policies,
execution models, slippage, reporting, and statistical controls. See the
[API guide](docs/api.md) and [examples](docs/examples.md).

## Reproduce and verify

```bash
# Rebuild the two reports and check them against the repository
python -m microalpha market-demo
python -m microalpha audit-demo
python -m microalpha verify docs/assets/market_case
python -m microalpha verify docs/assets/audit_lab
python benchmarks/bench_v030.py --output local_benchmark.json
git diff --exit-code -- docs/assets/market_case docs/assets/audit_lab

# Contributor gates
python -m pip install -e '.[dev]'
ruff check .
black --check .
isort --check-only .
mypy --follow-imports=skip \
  src/microalpha/audit_lab.py src/microalpha/multiple_testing.py \
  src/microalpha/engine.py src/microalpha/execution.py \
  src/microalpha/reporting/factors.py
pytest -m "not wrds" --cov=microalpha --cov-report=term-missing
python scripts/check_data_policy.py
git ls-files -z README.md PROJECT.md pyproject.toml LICENSE CHANGELOG.md \
  Makefile 'src/**' 'tests/**' 'scripts/**' '.github/**' \
  docs/index.md docs/market-case.md docs/audit-lab.md docs/architecture.md docs/api.md \
  docs/examples.md docs/reproducibility.md docs/leakage-safety.md \
  docs/benchmarks.md docs/limitations.md docs/portfolio_evidence_2026-07-11.md \
  docs/wrds.md docs/flagship_momentum_wrds.md docs/results_wrds.md docs/factors.md \
  docs/assets/engineering_benchmark_v030.json \
  'docs/assets/audit_lab/**' 'docs/assets/market_case/**' \
  | xargs -0 detect-secrets-hook --baseline .secrets.baseline
mkdocs build --strict
```

CI runs the supported Python matrix and enforces lint, format, types, secret
scanning, tests, coverage, both deterministic regenerations, artifact
verification, and strict docs.

Two earlier synthetic examples illustrate the reporting formats, [`artifacts/sample_flagship`](artifacts/sample_flagship) and
[`artifacts/sample_wfv`](artifacts/sample_wfv). They are historical examples;
the Audit Lab above is the canonical product demonstration.

## What happened when six hypotheses failed

Microalpha was also used for a preregistered 2017–2022 licensed-data research
campaign. Six frozen mechanisms—including momentum, residual momentum, low
volatility, reversal, a fundamentals composite, and an SEC cash-earnings
candidate—each failed at least one promotion gate. The strongest development
candidate reached net HAC Sharpe `0.4736`, missed the `0.50` threshold, and
failed harsh costs at `−0.1034`. The 2023–2025 confirmation set remains sealed.

The [decision record](docs/portfolio_evidence_2026-07-11.md) explains which
tests failed and why the confirmation window stayed sealed. The record
contains aggregate results only.

## Repository map

| Path | Role |
| --- | --- |
| `src/microalpha/` | Engine, events, data, strategies, execution, portfolio, risk, inference, reporting |
| `tests/` | Chronology, execution, holdout, statistics, artifact, CLI, and data-policy contracts |
| `docs/assets/market_case/` | Real-data ledger, folds, report, schema, source manifest, and receipt |
| `docs/assets/audit_lab/` | Generated public correctness evidence and SHA-256 receipt |
| `configs/` | Reproducible sample, public, and local licensed-data workflows |
| `docs/` | Product guides, methodology, API, limitations, and historical case study |
| `artifacts/` | Run-scoped simulation outputs; most generated paths remain untracked |

Historical project logs remain available for provenance, but a new user should
start with **Market Risk Case → Audit Lab → Architecture → Reproducibility → Limitations**.

## Limits and claim boundary

- Microalpha is research software, not a broker, execution venue, or live
  trading system.
- The Audit Lab is synthetic and deliberately adversarial. Its positive controls
  are not evidence of market predictability.
- Cost and impact models are configurable simulations; they are not calibrated
  to every asset, venue, or order type.
- Point-in-time safety ultimately depends on correct source availability
  metadata. A manifest cannot repair an incorrectly labeled dataset.
- Licensed-data research is reproducible only for authorized users with the
  exact source snapshot. The repository excludes restricted source rows.
- No public package is published to PyPI because that distribution name belongs
  to an unrelated project. Install this repository from source or a GitHub
  release artifact.

See [limitations](docs/limitations.md), [data policy](docs/wrds.md), and
[reproducibility](docs/reproducibility.md).

## License

Code is available under the [MIT License](LICENSE). Data sources and generated
research inputs may carry separate restrictions. The license does not grant
rights to third-party datasets.
