# Volatility targeting in US stocks<span id="what-did-a-smaller-drawdown-cost"></span>

A portfolio that adjusted its stock exposure each day lost **15.31%**
in its worst drawdown from January 2017 through September 2025.
A portfolio with a fixed 62.5% in stocks and the rest in cash lost
**22.38%**. The US market lost **34.22%**.

The daily rule also earned more than the fixed mix. That result depended
on one year. When both accounts started in 2018, the fixed mix
earned **10.37% a year** against **9.82%** for the daily rule.
Their worst drawdowns barely changed.

[See how each year affected the comparison](timing.md)

## The original backtest

<figure class="risk-chart" aria-label="Results for the same 2,198 trading sessions">
  <figcaption>Annual compound return</figcaption>
  <dl>
    <div class="daily"><dt>Daily target</dt><dd><span style="--bar:33.63%" aria-hidden="true"></span><strong>11.77%</strong></dd></div>
    <div><dt>Fixed mix</dt><dd><span style="--bar:30.49%" aria-hidden="true"></span><strong>10.67%</strong></dd></div>
    <div><dt>US market</dt><dd><span style="--bar:43.26%" aria-hidden="true"></span><strong>15.14%</strong></dd></div>
  </dl>
  <p>Largest decline from a previous peak</p>
  <dl>
    <div class="daily"><dt>Daily target</dt><dd><span style="--bar:43.74%" aria-hidden="true"></span><strong>−15.31%</strong></dd></div>
    <div><dt>Fixed mix</dt><dd><span style="--bar:63.94%" aria-hidden="true"></span><strong>−22.38%</strong></dd></div>
    <div><dt>US market</dt><dd><span style="--bar:97.77%" aria-hidden="true"></span><strong>−34.22%</strong></dd></div>
  </dl>
</figure>

Each decline starts at that portfolio’s own peak. The July 2026 report
attributes the 2,198 daily observations to the Kenneth R. French Data
Library. Only the daily rule paid trading costs in that comparison.
[Charging both portfolios for rebalancing](market-case.md#trading-after-a-price-move)
left the gap in drawdowns at 7.07 percentage points.

<a id="did-changing-exposure-improve-sharpe"></a>

## Risk and return

The [fixed mix](PORTFOLIO_IMPACT_BRIEF.md) used market volatility from
2010 through 2016 to set its weight once. The daily rule estimated volatility from the past 21 sessions
after each close. Both missed their 10% target. Realized volatility
was 12.03% for the fixed mix and 11.37% for the daily rule.

The daily rule also earned more per unit of risk in this sample.
Its lead in Sharpe over cash was 0.122. The paired 95% interval,
**−0.240 to +0.478**, spans both sides of zero. Resampling blocks
that average 15 sessions keeps many adjacent returns together. A [separate test of four lookbacks](reproducibility.md#two-different-questions)
found little evidence that any rule beat the fixed mix on average
daily return (p = 0.4665).

[Compare the rules, costs and uncertainty](market-case.md)

<a id="try-the-checks"></a>
<a id="check-the-arithmetic"></a>

## Check the results

With the [published figures](reproducibility.md#with-the-displayed-results-alone)
you can calculate the return gaps and the gain each portfolio needed
to recover. With an authorized copy of the historical report you can
also trace the decisions and costs behind the figures.

## Install the verifier

Start in an empty directory with Git, Python 3.12 and a POSIX shell.
The namesake package on PyPI is an unrelated third-party project.
Keep the revision printed below with your results.

```bash
git clone https://github.com/MateoBodon/microalpha.git --filter=blob:none --no-checkout
cd microalpha
git sparse-checkout set --no-cone '/src/' '/pyproject.toml' '/LICENSE'
git checkout --detach origin/main
git rev-parse HEAD
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
python -m microalpha verify --help
python -m microalpha.rebalance --help
```

[Replay the report](reproducibility.md#with-the-original-report),
[check the trading assumptions](reproducibility.md#trading-costs-and-timing)
or [work from Python](api.md). The [source notes](limitations.md)
explain which assumptions the historical record cannot settle.
