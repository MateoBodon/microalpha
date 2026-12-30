# Known Issues

- WRDS pipelines require local exports and are blocked without `WRDS_DATA_ROOT` (see `docs/wrds.md`).
- `make export-wrds` requires local credentials with owner-only access and a connection to WRDS.
- Large data directories (`data_sp500/`, `data_sp500_enriched/`) are present; avoid deep parsing in automation.

## Timing in the market comparison

The July report charges for changes in the daily target and leaves the
fixed portfolio’s trades free. The [rebalancing comparison](../docs/market-case.md#trading-after-a-price-move)
prices both sets of trades. It also [delays each signal](../docs/timing.md)
by one more session. The report cannot establish when the signal
reached a trader or which prices were available for execution.

## Execution timing

The [earlier simulator](../docs/agent_runs/20261230_165802_ticket-106_pending-slices/RESULTS.md)
could increase an early purchase when later quotes disappeared.
The engine now waits for observed quotes. It assumes that orders
can wait through a halt and that the market can absorb each modeled
fill. The quote alone cannot establish either condition.

The [share reconciliation](../docs/architecture.md#unfilled-shares)
covers the built-in quote queue. Check the schedule separately for
custom executors, subclasses and the limit order book. Direct
`VWAP.execute` uses realized volumes. Running it in place of the engine
would introduce future information.

## Market case v1

GitHub omits the guide’s chart styles. The [Sharpe comparison](../docs/market-case.md#how-uncertain-is-the-difference)
therefore gives the interval bounds in text. Keep them in sync with
the [plot](../docs/assets/replay_intervals.svg) when the study changes.

The [plot script](../scripts/plot_market_replay.py) checks the receipt
digest in the replay summary. A change to the generator’s source can
invalidate an older summary even if the study outputs are unchanged.

The code license does not establish redistribution rights for the factor
input or its daily ledger. Keep both out of the documentation build.
The site filter has no effect on source history or existing copies.
Treat any new distribution of either file as a separate rights decision.

The frozen report uses a zero hurdle in its Sharpe field, starts drawdown
at the first close and assumes one-row availability. Its fixed publisher and
headline copy describe only the reference snapshot. Never cite a custom
market-demo input as that snapshot. Use the independent replay described in
docs/market-case.md to check ledger semantics and cash-relative ratios.

A pass is conditional on the listed checks. Inspect skipped_checks and outside_scope in the CLI output. The replay bounds quantization errors and cannot establish the authenticity of the supplied files. A printed zero can mask a positive selection score. Optional resampling needs the original input and an explicit seed assumption. The v1 receipt omits that seed. Without the input, signed statistics are only claims in the supplied files. Use the source to check those signs and distinguish candidates that tie at displayed precision.

## Ordering of stock prices

On [6b159b7](https://github.com/MateoBodon/microalpha/blob/6b159b7ff4a1a83806ec9672561c03c749eb8b01/src/microalpha/data.py)
an event clock could move forward even as a history lookup read a
future price. File order controlled the history and some execution
dates. Loading now rejects missing, repeated and decreasing timestamps
and a repeated symbol name. Time zones must be resolved before export.

For an older run, confirm the [original file order](../docs/leakage-safety.md#prices-in-file-order)
and the source’s publication times before relying on a fill. A revised
price can have an old date. The checks cannot establish which vintage
of a quote was available. The strict daily panel already checked
time order. The market study reads factors through a separate path.

## Historical rolling output

Keep the saved rolling reports out of performance comparisons. Their dates
can overlap, cash resets can enter the return series and a late membership
list can reach an earlier decision. An earlier short window assigned all
four models the same zero score.

The revised tests check the [accounting rules](../docs/rolling-accounts.md).
The sample membership history ends in December 2020. The tests assume
a fixed panel and known weekday calendar. The immediate-or-cancel model
can suppress all slippage. The independent test accounts have no exit trades between
them. A continuous strategy would have different costs and holdings.

A position check at the decision close cannot bound the marked value after
a price change or commission. The single-run budget can leave holdings
untouched for most of the path. The alternative borrowing bills hold
quantities fixed.

An earlier draft of the strict daily report compared only the cash
endpoint. The full comparison now requires the matching control file.
Use a fresh run for that table and overlay. Its long-only reference
assumes fractional shares and no costs. The results do not measure
skill or adjust for differences in exposure.

A separate cost calculation used to divide by variation at the scale
of price rounding. The scenarios now use the same account metrics as the
headline. Read zero Sharpe for a flat series as a display convention.

## Benchmark dates

The historical active harness writes a fixed July 2026 measurement date.
Do not use that date as evidence of when a new run happened.
The [benchmark guide](../docs/benchmarks.md) explains why the two old
measurements cannot establish a speedup.
