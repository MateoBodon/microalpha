<!--
generated_at: 2026-01-26T01:36:06Z
git_sha: e76eb4d576ccbbe4c9af89e8eb9142ea6858a56d
branch: main
commands:
  - python3 tools/agentic/project_state_refresh.py --zip
-->


# Current Results

## Volatility targeting over different periods

Charging both portfolios to rebalance left the difference in worst
drawdowns at 7.07 percentage points. In the [comparison of trading schedules](../docs/timing.md),
the daily rule gained 1.04 points a year over the fixed mix. A one-session
delay reduced that gap to 0.53 points. Starting afresh in 2018 put the
fixed mix ahead. The [calculation](../docs/agent_runs/20261230_185409_ticket-107_rebalancing/RESULTS.md)
uses the original reported positions and returns.

## Orders near the end of a sample

If a stock’s history ended before a split order finished, earlier
versions could increase the size of the first fill. The corrected
[quote queue](../docs/architecture.md#unfilled-shares) leaves the
missing shares unfilled. The saved reports alone cannot establish
which orders were affected. No historical return was recalculated.

## Stock simulations that need a calendar check

The sample runs below used an earlier CSV reader. Its event stream
could disagree with the prices a strategy saw or skip quotes entirely.
Exclude `artifacts/sample_flagship`, `artifacts/sample_wfv` and
`artifacts/sample_wfv_holdout` from performance comparisons.

The historical December and January stock simulations also used
the multi-stock reader. The exporter ordered rows by ticker and date,
but the evidence here does not establish uniqueness in the original
inputs. The July stock report alone does not identify the reader
for every run. Keep the original rejections in place and leave the
2023–25 confirmation period sealed. This repair did not rerun
simulations on licensed records.

The [market study](../docs/market-case.md) uses a separate factor
reader and retains its reported figures. Its original release times
and data vintage remain unresolved.

## Seven synthetic test accounts

The [rolling example](../docs/rolling-accounts.md) uses 315 distinct
weekdays. The linked index ends at 89.92, compared with 89.40 after
repricing the same fills and 89.22 after a full market-order rerun.
Treat those as regression checks on invented inputs.

The separate single account made its last trade 364 marks before the end.
Borrowing made up 99.92% of recorded costs. On the same 495 dates,
the account finished at $988,623.92 after costs, idle cash at $1 million
and a long-only price index at $960,075.84 before costs. Exposure and
trading constraints differ across the three. No new research data entered
either demonstration. The historical reports and the market study retain
their original figures.

## December 2026 review

**Keep the historical rolling and flagship examples below out of
performance comparisons.** The [timing review](../docs/leakage-safety.md)
documents a cash restart, overlapping dates, an early universe snapshot
and a training grid with no score separation.

The separate [market replay](../docs/market-case.md) checked 2,198 daily
observations. With the original factor input and default seed assumption,
it reproduced all 1,999 maxima in order, 932 exceedances and four interval
endpoints. The corrected selection p-value remains 0.4665. The paired
15-session interval for the cash-relative Sharpe difference includes zero.

# Historical results


## Sample bundle (README + artifacts)

- Run: `artifacts/sample_flagship/2025-10-30T18-39-31Z-a4ab8e7`
- Sharpe (HAC): -0.66
- MAR (Calmar): -0.41
- Max DD: 17.26%
- RealityCheck p-value: 0.861
- Turnover: $1,211,971.84

- Walk-forward: `artifacts/sample_wfv/2025-10-30T18-39-47Z-a4ab8e7`
- Sharpe (HAC): 0.22
- MAR (Calmar): 0.03
- Max DD: 34.79%
- RealityCheck p-value: 1.000
- Turnover: $28,525,695.10

- Holdout WFV: `artifacts/sample_wfv_holdout/2025-12-22T00-40-53Z-99a072e`
- Holdout Sharpe (HAC): 1.29
- Holdout MAR (Calmar): 4.03
- Holdout Max DD: 9.36%
- Holdout Turnover: $5,417,903.30



## WRDS results (docs/results_wrds.md)

- Latest run: 2026-01-26T01-22-23Z-e76eb4d
- Snapshot:
  - Sharpe_HAC: 0.27
  - MAR: 0.21
  - Max Drawdown: 3.41%
  - Turnover: $14.75MM
  - Reality Check p-value: 0.988
  - SPA p-value: 0.015
- Report: `reports/summaries/wrds_flagship.md`


## WRDS smoke (docs/results_wrds_smoke.md)

- Latest run: 2025-12-24T05-15-43Z-559a99e
- Snapshot:
  - Sharpe_HAC: 0.00
  - MAR: 0.00
  - Max Drawdown: 0.07%
  - Turnover: $434.24K
  - Reality Check p-value: 1.000
  - SPA p-value: n/a
- Report: `reports/summaries/wrds_flagship_smoke.md`
- Note: Smoke run validates WRDS pipeline wiring; metrics are not interpretable for performance.


## Latest progress (PROGRESS.md)

- Date: 2026-01-26
- ### Done
- - Ticket-24: WRDS flagship rerun completed with local exports at `/srv/data/wrds/wrds`; resume metrics refreshed. Artifacts: `artifacts/wrds_flagship/2026-01-26T01-22-23Z-e76eb4d/`. Run log: `docs/agent_runs/20260126_011723_ticket-24_wrds-resume-metrics-refresh/`.


## Recent run logs (docs/agent_runs, last 3)

- `20260126_011723_ticket-24_wrds-resume-metrics-refresh` — Reran WRDS flagship + report with `WRDS_DATA_ROOT=/srv/data/wrds/wrds` and refreshed resume metrics. (docs/agent_runs/20260126_011723_ticket-24_wrds-resume-metrics-refresh/RESULTS.md)
- `20260125_224419_ticket-23_wrds-holdout-nonzero-trades` — Added holdout diagnostics (order-flow + filter diagnostics) and a hard guardrail for zero-trade holdout runs in `src/microalpha/walkforward.py`. (docs/agent_runs/20260125_224419_ticket-23_wrds-holdout-nonzero-trades/RESULTS.md)
- `20260125_205959_ticket-22_wrds-resume-metrics` — Ran WRDS holdout WFV with `configs/wfv_flagship_wrds.yaml` using `WRDS_DATA_ROOT=/srv/data/wrds/wrds`; run_id `2026-01-25T21-01-51Z-4d08d18`. (docs/agent_runs/20260125_205959_ticket-22_wrds-resume-metrics/RESULTS.md)


Sources: `README.md`, `PROGRESS.md`, `docs/results_wrds.md`, `docs/results_wrds_smoke.md`, sample metrics under `artifacts/sample_flagship/`, `artifacts/sample_wfv/`, `artifacts/sample_wfv_holdout/`, and recent `docs/agent_runs/*/RESULTS.md`.

## Independent market case replay

The published ledger yields excess Sharpe of 0.8275 net and 0.7058 for
both benchmarks. The paired 15-session interval for the difference spans
−0.240 to +0.478. The original corrected mean differential return test
remains p=0.4665. See docs/market-case.md for scope and commands.

The 1,999 recorded maxima imply exactly 932 exceedances. All five path summaries and nine annual folds reconcile to the rounded ledger.
