# Changelog

## [Unreleased]

### Volatility targeting and the cost of rebalancing

- [Compare two trading schedules](docs/timing.md) on the same dates
  and see how much each year contributed to the return gap.
- [Charge both portfolios](docs/market-case.md#trading-after-a-price-move)
  for the trades needed to restore their weights. The smaller drawdown
  persisted. Starting in 2018 reversed the return comparison.
- [Reproduce the calculations](docs/reproducibility.md#trading-costs-and-timing)
  from annual summaries or an authorized copy of the July 2026 report.
- The verifier can now run without building a font cache on first use.
  Matplotlib loads when a report needs a chart.

### Orders across multiple quotes

- The engine fixes the quantities when an order arrives and waits for
  fresh quotes. A shorter series can leave [unfilled shares](docs/architecture.md#unfilled-shares).
  A strict daily rebalance now detects outstanding quantities even on
  the last day.
- Direct summaries of sliced orders now use the last successful fill
  time and weight slippage by shares. Direct VWAP remains a retrospective
  calculation.

### Stock price files

- The CSV readers reject missing, repeated or decreasing timestamps
  before replay. Supply timestamps without time zones on a common
  clock and list each symbol only once. Earlier versions could
  skip observations or [read a future price](docs/leakage-safety.md#prices-in-file-order).

### Market study

- The [Sharpe comparison](docs/market-case.md#how-uncertain-is-the-difference)
  now explains the estimate and its uncertainty even when a reader
  sees only the text. The [chart](docs/assets/replay_intervals.svg)
  includes the three ranges in its accessible description.
- Compare the daily volatility target with a fixed mix and the US
  market on one scale. The [study](docs/index.md) now shows annual
  return before costs, after costs and at five times the modeled
  charges. Ticket 103 keeps the historical inputs and results intact.
- The [guide](docs/market-case.md) distinguishes the original
  total-return ratios from Sharpe over cash. It shows the paired
  intervals separately from the test of four lookbacks. The
  documentation build admits only the reader pages, stylesheet
  and interval plot.
- Use `verify --require-market` to check the report's daily accounting,
  five return series, annual summaries and cost assumptions. Adding
  `--input` checks the calibration history. With `--resample-seed`,
  the replay compares the historical draws under the supplied seed.
- An exact zero threshold gives a selection p-value of one. The
  verifier distinguishes a printed zero that might hide a small
  positive score. With the source it checks signs and the winner
  before rounding. `microalpha replay-test` exercises the checks.

### Event simulator

- Fixed overlapping test dates and excluded deposits from
  [linked returns](docs/rolling-accounts.md). Training draws remain
  with each window.
- Added strict daily decisions with membership and price history,
  execution after the decision and joint limits when sizing orders.
  The checks cover capital, financing, turnover and solvency.
- Sample Make targets now write to `artifacts/_local`. Reports default
  to the run directory. The single-account summary separates the
  costs of fills and borrowing.
- The strict daily report compares cash and a passive index on the
  account calendar. Rebuild the sample for the companion control
  file. Cost scenarios use the same ratio conventions as the account.

## [0.3.0] - 2026-07-15

### Added
- Receipt-bound real-data Market Risk Case with strict t+1 chronology,
  risk-matched and market baselines, annual folds, uncertainty, corrected
  selection inference, explicit commission/spread/impact costs, and SVG reports.
- Source-level data manifest, versioned artifact requirements, and
  `microalpha verify` / `python -m microalpha verify`.
- Explicit target-weight delta rebalancing with resize, flip, and
  drawdown-deleveraging regression tests.

### Changed
- README and Pages now lead with real empirical usefulness while retaining Audit
  Lab as the deterministic engineering-correctness layer.
- Supported Python range now includes Python 3.13 and portable module execution.

## [0.2.0] - 2026-07-15

### Added
- Deterministic synthetic Audit Lab covering point-in-time availability,
  event-time execution, cost reconciliation, and selection correction.
- Null-centered synchronous benchmark-differential max-statistic test.
- Byte-stable JSON, CSV, and SVG evidence with a SHA-256 receipt.

### Fixed
- Future fills are planned and materialized only when the engine reaches their
  market timestamp; positions, cash, P&L, turnover, and logs no longer mutate
  early.
- Public product, package metadata, documentation navigation, and claim
  boundaries now agree.
- Release automation no longer attempts to publish to an unrelated PyPI
  namespace; wheels are clean-installed, smoke-tested, attested, and attached to
  GitHub releases.

### Earlier project history
- A public-safe validation-frontier chart with its source CSV and an evidence note binding each published aggregate metric to the accepted 2026-07-11 research artifacts.
- Repository guardrails: pytest marker config, WRDS detection helpers, log fan-out to `artifacts/logs/`.
- Pre-commit automation (black, isort, ruff, detect-secrets) plus tightened `.gitignore`.
- WRDS-focused Makefile targets, CHANGELOG bootstrap, and CI/docs placeholders for analytics & reporting.
- Hardened WRDS exporter (dlret merge, Parquet partitions, metadata, manifests) and signal-builder CLI for analytics.
- Dedicated WRDS summary renderer + docs integration, Hansen SPA/FF factors wiring, and regression tests for summaries/markers.
- Daily FF5+MOM factor bundle from Ken French data plus WRDS image assets under `docs/img/wrds_flagship/`.
- ticket-01: WRDS smoke Makefile targets and smoke report outputs.
- ticket-11: data policy checker script + allowlist, Make target, and pytest enforcement.
- ticket-12: PnL integrity checks with `integrity.json`, diagnostic script, and `run_mode` support for smoke/dev runs.
- ticket-12: `make test-fast` alias for a fast deterministic pytest run.
- ticket-12: WRDS_DATA_ROOT local-doc fallback (reads `docs/local/WRDS_DATA_ROOT.md` when env var is unset).
- ticket-04: explicit unsafe execution opt-in with manifest flags (`unsafe_execution`, `unsafe_reasons`, `execution_alignment`) and report banners.
- ticket-04: red-team leakage tests for future-dated signals and unsafe execution configs.
- ticket-13: non-degenerate WFV selection constraints (min_trades/min_turnover) with manifest/report surfacing and WRDS configs updated.
- ticket-13: flagship momentum filter diagnostics added to WFV grid exclusions/folds for per-rebalance coverage counts.
- ticket-14: order-flow diagnostics capturing post-signal sizing/orders/broker/fills with per-rebalance payloads and WFV fold attachments.
- ticket-16: run-log validator script + `make validate-runlogs` target to enforce META.json integrity.
- ticket-05: deterministic runs index registry builder, Make target, and run registry documentation.
- ticket-17: baseline suite computation with `baselines.csv`/status plus baseline comparison table + overlay plot in summary reports.
- ticket-18: agentic system scaffold (PROJECT.md, agentic tools, and run-log templates).
- ticket-22: WRDS resume metrics summary (`docs/results_wrds_resume.md`) for run `2026-01-25T21-01-51Z-4d08d18`.
- ticket-23: holdout order-flow + filter diagnostics and a hard guardrail for zero-trade holdout runs.


### Changed
- Reorganized the repository README around the research problem, quickstart, architecture, validation evidence, reproducibility, and explicit status/limitations.
- Walk-forward WRDS config aligned to available universe coverage (2013–2019) to restore non-degenerate holdout metrics.
- WRDS flagship run now uses 3y/9m folds (21 folds), trimmed grid (top_frac × turnover only), higher turnover cap, and produces reproducible signals/analytics/factors/SPA assets for run `2025-11-12T18-50-58Z-b2eaf50` with docs, plots, and summaries updated in lockstep.
- ticket-01: WRDS configs now surface gross leverage/single-name caps and borrow model; reporting now includes net/gross exposure + cost breakdown.
- WRDS smoke report tolerates zero SPA comparator t-stats (smoke-only) to keep validation runs unblocked.
- WRDS summary now reports the actual docs image root used for the run.
- ticket-08: reporting now skips invalid SPA inputs with explicit reasons and flags degenerate runs (zero trades/flat returns).
- ticket-01: WRDS summary now auto-generates degenerate SPA outputs when SPA artifacts are missing/invalid and validates SPA p-value bounds so reports never crash on SPA inputs.
- ticket-12: equity snapshots refresh after same-day fills, and reports now display an invalid-run banner when integrity checks fail.
- ticket-06: gpt-bundle now refuses dirty worktrees to keep bundles commit-consistent.
- ticket-06: stop ignoring `project_state/` and `docs/agent_runs/` so audit artifacts are tracked.
- ticket-06: gpt-bundle honors `BUNDLE_TIMESTAMP` for deterministic bundle paths.
- ticket-02: Walk-forward runs now support explicit holdout ranges with separate holdout artifacts, selection summaries, and OOS returns; WRDS/sample configs updated for holdout evaluation.
- ticket-07: gpt-bundle now records commit ranges and verifies DIFF.patch against bundled files; holdout test now proves selection excludes holdout data.
- ticket-09: gpt-bundle now validates META.json ticket ids against sprint tickets before bundling.
- ticket-03: factor regression now enforces index alignment, requires explicit resampling for frequency mismatches, and reports frequency + sample size metadata (CLI includes resample flags).
- ticket-04: engine rejects signals with timestamps that do not match the current market event.
- ticket-14: weight-based sizing no longer falls back to default qty when weight rounds to zero; cap breaches clip weight-based orders instead of dropping, and diagnostics track clip counts.
- ticket-15: SPA grid-returns loading reindexed to avoid KeyErrors; SPA outputs now include `spa_status`/`spa_error`, and WRDS summaries gate headline language when SPA fails.
- gpt-bundle: allow optional `git_sha_after_ref` in META.json to derive diff ranges while keeping concrete git SHA metadata.
- ticket-26: gpt-bundle now stashes/restores dirty worktrees when bundling and includes a dirty-tree pytest guard.
- test-fast now includes run-log validation before pytest.
- Cost sensitivity note now clarifies borrow costs are logged separately and not scaled.
- ticket-19: cleaned scaffold residue and tracked agentic run logs + project_state indices.
- ticket-19a: pandas 3 compatibility fixes for multi-asset timestamps and analytics timestamp filling.
- ticket-19a: refreshed project_state indices, validated scaffold state, and recorded commit/run logs.
- ticket-24c: shipped WRDS refresh outputs so resume metrics/docs/report images reference run `2026-01-26T01-22-23Z-e76eb4d`.
- ticket-24d: finalized WRDS refresh audit docs/run logs and bundle for run `2026-01-26T01-22-23Z-e76eb4d`.
