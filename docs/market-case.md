# How much did changing exposure help?

From January 2017 to September 2025, the volatility target had a
smaller worst loss than either benchmark. The return comparison
depends on how much risk the benchmark took.

Against a fixed 62.5% market allocation, the target reduced the
worst drawdown by **7.07 percentage points** and earned **1.10 points
more** in annualized return. Against the full market, it earned
**3.37 points less**.

| 2,198 sessions | Target | Market | Fixed |
| --- | ---: | ---: | ---: |
| Worst drawdown | −15.31% | −34.22% | −22.38% |
| Annual compound return | 11.77% | 15.14% | 10.67% |
| Annualized volatility | 11.37% | 19.25% | 12.03% |
| Sharpe over cash | 0.8275 | 0.7058 | 0.7058 |
| July 2026 total return ratio | 1.0362 | 0.8290 | 0.9030 |

The target pays modeled trading costs. Neither benchmark pays them.
Each drawdown measures the decline from that portfolio's own running
peak, including opening wealth. The original calculation began at the
first close. Including opening wealth leaves the displayed losses unchanged.
Return compounds over 252 sessions per year. Annualized volatility uses
the sample standard deviation of daily total returns.

## How the two lower-risk portfolios differed

Both aimed for 10% annual volatility. The fixed portfolio set its weight
once by dividing 10% by annualized volatility over 2010–16.
It held about 62.5% of its value in the market each day and the rest
in cash. The target repeated the calculation after each close using
the most recent 21 sessions. The next session carried the new weight.

Both rules use the market's daily excess return to estimate risk and
cap exposure at 150%. The rolling estimate divides the sum of squared
deviations by 21. The calibration estimate uses the sample correction,
dividing by the number of observations less one. Both annualize daily
volatility by multiplying by the square root of 252. The realized
volatilities of 11.37% and 12.03% show why a common target does not
guarantee the same risk.

## Why both benchmarks have the same Sharpe

Let `x` be the daily US market return above cash and `w` the fixed
market weight of 0.625002, rounded. The fixed portfolio earns `w × x`
above cash. Multiplying every observation by a positive constant
multiplies its mean and standard deviation by the same amount.

```text
Sharpe over cash = √252 × mean(x) / sample_sd(x)
Fixed Sharpe     = √252 × w × mean(x) / (w × sample_sd(x))
```

That explains the identical 0.7058 values. In the July 2026 report,
the field named `sharpe` used total daily returns in the numerator
and denominator. Cash varies over time and remains in both series.
The simple scaling argument no longer applies. The old fixed ratio
of 0.9030 and market ratio of 0.8290 should stay labeled with that
definition.

## How uncertain is the difference?

The target led each benchmark by 0.122 in annualized Sharpe over cash.
Resampling the same dates for all three portfolios gives
a wide range of plausible differences.

| Mean block length | Paired 95% interval for the gap |
| ---: | ---: |
| 5 sessions | −0.261 to +0.474 |
| 15 sessions | −0.240 to +0.478 |
| 60 sessions | −0.215 to +0.422 |

[![Every paired interval includes zero. Open the full chart.](assets/replay_intervals.svg)](assets/replay_intervals.svg)

The middle row uses the 15-session setting from the original selection
test. The other rows vary only the mean block length and random stream.
All three intervals include zero. They condition on the realized paths
and assume the dependence in these returns is stable over time.
The [resampling procedure](reproducibility.md#two-different-questions)
explains why these intervals and the four-lookback test answer
different questions. Neither establishes alpha.

## Who pays for trading?

The portfolio can lend or borrow at the daily risk-free rate, `RF`.
For each session the model uses the exposure set at the preceding
close and the current market excess return, `Mkt_RF`.

```text
gross return = RF + weight × Mkt_RF
turnover     = |weight − previous weight|
participation = turnover × $1 million / $20 billion
cost in basis points = turnover × (0.35 + 0.50 + 10 × √participation)
net return   = gross return − cost in basis points / 10,000
```

The cost terms are commission, half the bid–ask spread and assumed
market impact. The model holds the portfolio size and daily volume
assumptions fixed. It charges for changes in target weights, ignores
drift in holdings between closes and gives the fixed portfolio free
rebalancing.

Turnover averaged 7.13 times portfolio value per year. Modeled charges
summed to **6.2 basis points per year**. Compounding the gross and net
returns separately gives a slightly larger gap of **6.95 basis points**
in annualized return.

## What the dates mean

The [market generator](https://github.com/MateoBodon/microalpha/blob/89a31f7ce2705893d5be9ab5c5fa48c9eb417af5/src/microalpha/market_case.py)
labels the source as a Kenneth R. French Data Library snapshot from
an earlier WRDS workflow. It writes that label even if the input
changes. The [verifier](https://github.com/MateoBodon/microalpha/blob/89a31f7ce2705893d5be9ab5c5fa48c9eb417af5/src/microalpha/market_replay.py)
can check for an exact match to the recorded input. That check
cannot establish where the data came from or permission to share them.

The study uses US market excess returns and the risk-free rate.
Its 3,960 observations run from 4 January 2010 through 30 September
2025. The first years set the fixed weight and supply history for
the rolling rule. The comparison covers the remaining 2,198 sessions,
starting on 3 January 2017.

The study assumes a return is known after that session's close.
A one-session lag does not establish when the historical data were
actually available or at what price an order could have filled. The
[account simulator](architecture.md) is separate. All years in this
study belong to one continuous path.

The original report keeps its definitions. [Check the results locally](reproducibility.md)
or [review the assumptions and credits](limitations.md).
