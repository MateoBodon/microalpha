# What a passing check means

The [interactive ledger](assets/replay.html) shows a trade that fits the
leverage limit and has a valid checksum. It still contradicts yesterday’s
decision. Each check answers a different question.

| Check | A pass tells you | What can still go wrong |
| --- | --- | --- |
| File hashes | The listed bytes match the supplied receipt. | An incorrect report can ship with a matching receipt. |
| Market replay | The ledger passes the listed accounting, timing and statistical checks. | Early rolling windows need more history. Printed precision can leave a range of answers. |
| Replay with source | The supplied CSV matches the recorded digest and reconciles the calibration and candidate scores. | The publication time and original vintage can still be unknown. |
| Replay with source and seed | The specified seed reproduces the reported maxima, count and interval endpoints. | The original receipt omits the seed. Other choices or samples may give different results. |
| [Linked accounts](rolling-accounts.md) | Each fresh deposit stays out of returns. | Positions can remain open at the last mark. Closing or carrying them would change costs. |
| [Training draws](rolling-accounts.md#how-to-challenge-the-result) | The tested seed and block rule reproduce the maxima. | A per-window training test cannot establish out-of-sample skill. |
| Audit Lab | Deliberately constructed mistakes change the outputs in a known way. | A different implementation may fail for other reasons. |

Always read `verification_scope`, then `skipped_checks` and `outside_scope`
inside the market `replay` result. The command-line status alone cannot
tell you which checks ran. The [reproduction guide](reproducibility.md)
explains a case where rounding a score to zero changes the apparent p-value.

## Performance and execution

The [market comparison](market-case.md) follows a published factor. It uses
assumed financing, trading costs and liquidity. The replay cannot tell you
whether a security would have traded at those prices. The observed Sharpe
gap is consistent with either sign. Live profitability, execution quality
and capacity remain open.

The [rolling example](rolling-accounts.md) uses six complete synthetic
price histories, fixed costs and a dated universe that stops updating
in December 2020. The newer runs correct the accounting and timing
problems in the [old reports](leakage-safety.md). They do not model
delistings, exchange holidays or live order books. The immediate-or-cancel
assumption can leave every fill with zero slippage.

Position limits apply when orders are sized. A price move or a fee can
push a marked position beyond the original threshold. Reserving capacity
can also prevent an exit. In the [single run](examples.md#run-the-sample-portfolio),
the last trade occurred 364 observations before the last mark.

## Data and software

The old `data_sp500/` directory lacks sufficiently clear membership and
adjustment history for performance claims. Licensed research exports stay
local. The public examples leave the sealed confirmation set untouched.
Keep the [data policy](wrds.md) with any reproduction.

The code uses the MIT license. Data providers set their own terms. For
this guide, install the [pinned GitHub source](index.md). The historical
release predates the additional checks. The package of the same name on
PyPI belongs to a different project.
