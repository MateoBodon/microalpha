# Excess returns and factor exposure<span id="which-return-did-the-comparison-use"></span>

The fixed mix holds about 62.5% of its value in the market. Above
cash it earns the same fraction of the market's excess return each
day. This lowers its volatility while leaving its
[Sharpe ratio over cash](market-case.md#why-both-benchmarks-have-the-same-sharpe)
unchanged.

A factor regression measures something else. Regressing that fixed
portfolio's excess return on the market excess return would recover
the fixed weight as the slope and zero as the intercept, apart from
rounding. The daily rule changes its weight over time. A single
slope would summarize exposure across different positions.

## Matching the observations

Use the same dates and return units for both sides of a regression.
To measure monthly excess return, compound the portfolio and cash
series separately for the month and then subtract. Forward-filling
a missing return would repeat an observation.

Report the period, benchmark, factors and method used to estimate
uncertainty with the intercept. Check [permission to use local inputs](wrds.md)
before sharing any output.
