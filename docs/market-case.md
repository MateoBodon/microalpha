# The cost of reducing drawdowns<span id="how-much-did-changing-exposure-help"></span>

A portfolio can soften a market decline simply by holding more cash.
In this backtest the worst loss fell from **34.22%** for the US market
to **22.38%** for a fixed mix of stocks and cash. Adjusting the stock
weight each day brought the worst loss down to **15.31%**. The daily
rule also earned more than the fixed mix. The [return advantage depended
on 2017](timing.md), when the rule often borrowed to hold more stock.

The July 2026 report covers January 2017 through September 2025.
It charges trading costs only to the daily rule.

| Portfolio | Annual return | Worst drawdown |
| --- | ---: | ---: |
| Daily rule | 11.77% | −15.31% |
| Fixed mix | 10.67% | −22.38% |
| US market | 15.14% | −34.22% |

Each drawdown starts at that portfolio's own running peak. The worst
declines need not coincide. Annual volatility was 19.25% for the market,
12.03% for the fixed mix and 11.37% for the daily rule.
[Check the cost arithmetic](examples.md#gross-and-net-returns).

<a id="how-the-two-lower-risk-portfolios-differed"></a>

## Two ways to target 10% volatility

**The fixed mix** used the 2010–16 history to estimate annual market
volatility at about 16%. Dividing the 10% target by that estimate gave
a stock weight of 62.5%. The model restored that weight every day and
held the balance in cash.

**The daily rule** repeated the calculation at each close, using the
latest 21 market returns above cash. A sufficiently large jump in estimated
volatility reduced the next session's exposure. In a quiet market, the rule could
borrow to hold up to 150% in stocks. The same cap applied to the
fixed mix.

The timing matters. A price drop can change the following day's
weight, too late to cushion the loss that prompted the cut. If prices
rebound immediately, the portfolio participates at the lower weight.

<details class="cost-note">
  <summary>Volatility, compounding and drawdown conventions</summary>
  <p>Both estimates use the market’s daily return above cash. The
  rolling estimate divides the sum of squared deviations by 21.
  The calibration estimate divides by the number of observations
  less one. Both multiply the daily standard deviation by √252.</p>
  <p>The table reports realized volatility using the sample standard
  deviation of daily total returns. Compound return raises the final
  wealth multiple to the power 252/2,198 and subtracts one.</p>
  <p>The replay includes opening capital in the running peak. The
  July 2026 report started at the first close. Both conventions
  give the same worst drawdowns here.</p>
</details>

<a id="who-pays-for-trading"></a>
<a id="trading-costs"></a>

## Trading costs in the July report

Annual compound return fell from **11.84%** before costs to **11.77%**
after costs. Charging five times as much lowered it to **11.50%**.
That still exceeded the fixed mix's 10.67%. This sensitivity check
keeps the weights unchanged. It cannot tell us which trades would
have filled.

The portfolio can lend or borrow at the daily risk-free rate, `RF`.
For each session, `w` is the weight set at the previous close and
`Mkt_RF` is the current market return above cash.

```text
gross return  = RF + w × Mkt_RF
turnover      = |w − previous w|
participation = turnover × $1 million / $20 billion
cost in bp    = turnover × (0.35 + 0.50 + 10 × √participation)
net return    = gross return − cost in bp / 10,000
```

The first two charges cover commission and half the bid–ask spread.
The third models market impact using a $1 million portfolio and
$20 billion in daily trading volume. Turnover measures changes in
target weights and ignores how the holdings drift between closes.

Annual turnover averaged 7.13 times portfolio value. Adding up the
daily charges gives **6.2 basis points per year**. Compounding the
gross and net returns separately gives a gap of **6.95 basis points** in
annual return. Each charge changes the capital that earns the following returns.

## Trading after a price move

A fixed weight still takes work to maintain. Start with $50 in stock
and $50 in cash. If the stock rises to $60 and cash stays at $50,
a 50% target now calls for $55 of stock before fees. Counting only
changes in the target misses the sale.

The second calculation charges every portfolio for its opening trade
and for the stock needed to restore its target after prices move.
It uses the July report’s commission, spread and impact rates.
On the same 2,198 dates, the daily portfolio traded **7.35 times**
its value per year and the fixed mix traded **0.54 times**.
Their annual charges came to 6.41 and 0.46 basis points.

| After trading costs | Annual return | Worst drawdown |
| --- | ---: | ---: |
| Daily rule | 11.77% | −15.31% |
| Fixed mix | 10.66% | −22.38% |
| Monthly rebalancing to the fixed weight | 10.55% | −22.17% |
| Daily rule without borrowing | 11.22% | −14.39% |

Trading less often did little to close the gap in drawdowns.
The monthly portfolio restored its stock weight before each month’s
first close-to-close return and let it drift between trades. The last
row keeps the daily rule but caps its stock allocation at 100%.
In this period, giving up leverage reduced both the worst loss
and the compound return.

Borrowing at three percentage points above cash reduced the daily
rule’s annual return to 11.48%. The fixed mix never borrowed.
[Waiting one extra session](timing.md#waiting-one-more-session)
cut the rule's lead over the fixed mix roughly in half on the dates
available to both schedules.

[Check how trades are financed](reproducibility.md#trading-costs-and-timing)

<a id="why-both-benchmarks-have-the-same-sharpe"></a>

## Sharpe ratios and cash

The fixed mix looks better than the market in the July 2026 report's
`sharpe` field. That ratio used total returns. Cash earned interest,
and that interest stayed in both the mean and the standard deviation.

| Portfolio | Total return ratio | Sharpe over cash |
| --- | ---: | ---: |
| Daily rule | 1.0362 | 0.8275 |
| Fixed mix | 0.9030 | 0.7058 |
| US market | 0.8290 | 0.7058 |

Subtract cash each day and the difference disappears. Let `x` be
the market's daily return above cash. The fixed mix earns `w × x`
above cash, where `w` is positive and constant (0.625002, rounded).
The weight cancels.

```text
Market Sharpe = √252 × mean(x) / sample_sd(x)
Fixed Sharpe  = √252 × w × mean(x) / (w × sample_sd(x))
```

That cancellation explains the tie. The daily rule’s [market exposure](factors.md)
varies, so its Sharpe can differ.

Once the fixed mix pays to rebalance, it no longer earns a constant
multiple of the market’s excess return. The two ratios over cash
separate slightly, to 0.7054 for the fixed mix and 0.7057 for the
market. The daily rule’s ratio is 0.8273. Its estimated advantage
over the fixed mix still has a wide 95% interval, from −0.240 to
+0.479 with blocks averaging 15 sessions.

<a id="how-uncertain-is-the-difference"></a>
<a id="uncertainty-in-the-sharpe-comparison"></a>

## Uncertainty in the original comparison

The daily rule’s Sharpe ratio over cash was **0.122 higher** than
the ratio for either benchmark. All three confidence intervals for
that gap extend below zero.

The paired bootstrap draws blocks of consecutive trading sessions,
using the same dates for all three portfolios. Longer blocks keep
more of each market rally or selloff together.

<figure class="intervals" aria-label="Difference in annualized Sharpe over cash, daily target minus either benchmark">
  <figcaption>95% intervals for the Sharpe difference by mean block length</figcaption>
  <dl>
    <div>
      <dt>5 sessions</dt>
      <dd>−0.261 to +0.474</dd>
      <dd class="track" aria-hidden="true"><span style="--left:4.88%;--right:3.20%"></span></dd>
    </div>
    <div class="daily">
      <dt>15 sessions</dt>
      <dd>−0.240 to +0.478</dd>
      <dd class="track" aria-hidden="true"><span style="--left:7.52%;--right:2.71%"></span></dd>
    </div>
    <div>
      <dt>60 sessions</dt>
      <dd>−0.215 to +0.422</dd>
      <dd class="track" aria-hidden="true"><span style="--left:10.65%;--right:9.77%"></span></dd>
    </div>
  </dl>
  <p class="interval-key"><span class="equal">Equal ratios (0)</span><br>
  <span class="estimate">Observed gap (+0.122)</span></p>
</figure>

The original selection test used a mean block length of 15 sessions.
Each row uses a different random stream, so changes in the endpoints
reflect both the block length and the draw of dates. The calculation
assumes that dependence between returns is stable over time.
[Compare the intervals on a common scale (SVG)](assets/replay_intervals.svg).

These intervals hold the trading rule fixed. A
[separate comparison of four lookbacks](reproducibility.md#two-different-questions)
tests mean daily return against the fixed mix. It gives `p = 0.4665`.
Neither result establishes alpha.

<a id="what-the-dates-mean"></a>

## Source and timing

The [generator](https://github.com/MateoBodon/microalpha/blob/89a31f7ce2705893d5be9ab5c5fa48c9eb417af5/src/microalpha/market_case.py)
attributes the snapshot to the Kenneth R. French Data Library through
an earlier WRDS workflow. It writes the same label for any input. The
[verifier](https://github.com/MateoBodon/microalpha/blob/89a31f7ce2705893d5be9ab5c5fa48c9eb417af5/src/microalpha/market_replay.py)
can compare the input with the recorded fingerprint. A match leaves
the publisher's identity and redistribution rights unresolved.

The 3,960 observations run from 4 January 2010 through 30 September 2025.
Data through 30 December 2016 set the fixed weight and supply the
opening history for the daily rule. The comparison starts on 3 January
2017 and covers 2,198 sessions in one continuous account.

The model assumes the factor return is available after its dated close.
The [one-session lag](leakage-safety.md) cannot establish when that version of the series
was published or which price an investor could obtain. The
[order simulator](architecture.md) plays no part in this comparison.
