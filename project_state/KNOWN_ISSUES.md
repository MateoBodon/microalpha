# Known Issues

- WRDS pipelines require local exports and are blocked without `WRDS_DATA_ROOT` (see `docs/wrds.md`).
- `make export-wrds` requires `~/.pgpass` with 0600 perms and network access to WRDS.
- Large data directories (`data_sp500/`, `data_sp500_enriched/`) are present; avoid deep parsing in automation.

## Market case v1
The frozen report uses a zero hurdle in its Sharpe field, starts drawdown
at the first close and assumes one-row availability. Its fixed publisher and
headline copy describe only the reference snapshot. Never cite a custom
market-demo input as that snapshot. Use the independent replay described in
docs/market-case.md to check ledger semantics and cash-relative ratios.

A pass is conditional on the listed checks. Inspect skipped_checks and outside_scope in the CLI output. The replay bounds quantization errors and cannot establish the authenticity of the supplied files.
