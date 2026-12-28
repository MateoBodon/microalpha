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

The event simulator is separate. Its historical rolling example can count
a deposit as a gain. Other issues affect its available history and universe
selection. See the [timing review](leakage-safety.md) before interpreting
an old report. No result from those runs is used to support the market case.

## Data and software

The old `data_sp500/` directory lacks sufficiently clear membership and
adjustment history for performance claims. Licensed research exports stay
local. Neither public demonstration reads the sealed confirmation set.
Keep the [data policy](wrds.md) with any reproduction.

The code uses the MIT license. Data providers set their own terms. For
this guide, install the [pinned GitHub source](index.md). The historical
release predates the additional checks. The package of the same name on
PyPI belongs to a different project.
