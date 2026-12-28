# Known Issues

- WRDS pipelines require local exports and are blocked without `WRDS_DATA_ROOT` (see `docs/wrds.md`).
- `make export-wrds` requires local credentials with owner-only access and a connection to WRDS.
- Large data directories (`data_sp500/`, `data_sp500_enriched/`) are present; avoid deep parsing in automation.

## Market case v1
The frozen report uses a zero hurdle in its Sharpe field, starts drawdown
at the first close and assumes one-row availability. Its fixed publisher and
headline copy describe only the reference snapshot. Never cite a custom
market-demo input as that snapshot. Use the independent replay described in
docs/market-case.md to check ledger semantics and cash-relative ratios.

A pass is conditional on the listed checks. Inspect skipped_checks and outside_scope in the CLI output. The replay bounds quantization errors and cannot establish the authenticity of the supplied files. A printed zero can mask a positive selection score. Optional resampling needs the original input and an explicit seed assumption. The v1 receipt omits that seed. Without the input, signed statistics are only claims in the supplied files. Use the source to check those signs and distinguish candidates that tie at displayed precision.

## Rolling simulator results on hold

The legacy walk-forward report can treat a reset to starting cash as a gain or loss. Consecutive test dates overlap, short training grids can tie without trades and the flagship strategy can see a month-end snapshot too early. Do not cite these simulations as performance evidence or use them for selection. The [guide review](../docs/agent_runs/20261228_004032_ticket-100_replay-guide/RESULTS.md) gives the dates and amounts for a reproduction. The separate annual market case and Audit Lab do not use that path.

## Benchmark dates

The historical active harness writes a fixed July 2026 measurement date.
The [benchmark guide](../docs/benchmarks.md) marks the saved numbers as
historical and profiles a scratch run separately. Do not use the old
harness date as evidence of when a new run happened.
