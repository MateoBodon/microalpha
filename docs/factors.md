# Which return did the comparison use?

The [market study](market-case.md#why-both-benchmarks-have-the-same-sharpe)
subtracts the same daily cash return from every portfolio before
calculating Sharpe. The original July 2026 ratio used total returns.
A regression intercept answers a different question and cannot
substitute for either measure.

For a separate factor regression, align dates and units before
estimating exposures. Compound each return series to a common period
before subtracting cash. Forward-filling a missing return would repeat
an observation. Document the sample, benchmark, factor set and
uncertainty estimator with any intercept.

Use only authorized local inputs and keep the [data handling guidance](wrds.md)
with the analysis.
