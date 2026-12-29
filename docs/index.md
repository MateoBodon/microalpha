# Volatility targeting in US stocks<span id="what-did-a-smaller-drawdown-cost"></span>

From January 2017 through September 2025, a portfolio that adjusted its
stock exposure every day earned **3.37 percentage points less per year**
than the US market. It also took far less risk.

A closer comparison is a portfolio that kept **62.5% in stocks** and
the rest in cash. Both portfolios aimed for 10% annual volatility.
Against this fixed mix, the daily rule earned **1.10 points more per
year** and cut the worst drawdown by **7.07 points**.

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

Only the daily rule paid modeled trading costs. Each decline starts
at that portfolio’s own peak. The study attributes the 2,198 daily
observations to the Kenneth R. French Data Library.

<details class="cost-note">
  <summary>Trading costs and the return comparison</summary>
  <p>The daily rule earned <strong>11.84%</strong> a year before costs.
  Deducting commission, half the spread and an allowance for market
  impact brought it to <strong>11.77%</strong>. At five times those
  charges the return fell to <strong>11.50%</strong>, still above the
  fixed mix’s 10.67%.</p>
  <p>The calculation keeps the daily weights unchanged. Actual
  financing costs, prices and fills could change the result.</p>
</details>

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
This revision includes the cash comparison added after the 15 July 2026
release.

```bash
git clone https://github.com/MateoBodon/microalpha.git --filter=blob:none --no-checkout
cd microalpha
git sparse-checkout set --no-cone '/src/' '/pyproject.toml' '/LICENSE'
git checkout --detach 89a31f7ce2705893d5be9ab5c5fa48c9eb417af5
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
python -m microalpha verify --help
```

Look for `--require-market`, `--input` and `--resample-seed` in the
help. Then [replay the report](reproducibility.md#with-the-original-report)
or [check it from Python](api.md). The [source and scope notes](limitations.md)
explain which assumptions a replay cannot test.
