# Microalpha

Microalpha tests how much protection a daily volatility target added
beyond holding some cash. In a backtest from January 2017 through
September 2025, the worst drawdown was **34.22%** for US stocks,
**22.38%** for a fixed mix of stocks and cash and **15.31%** for
the portfolio that adjusted its stock exposure each day.

After modeled trading costs, the daily rule returned **1.10 percentage
points more per year** than the fixed mix. It trailed the full market
by **3.37 points**. The evidence for a lasting advantage over the fixed
mix is weak.

[Read the market study](https://mateobodon.github.io/microalpha/) ·
[Check the calculations](docs/reproducibility.md) ·
[Python examples](docs/api.md)

## How the portfolios compared

Both lower-risk portfolios aimed for 10% annual volatility. The daily
rule used the previous 21 sessions to set each day's market weight.
The fixed mix kept **62.5%** in stocks and the rest in cash, based on
market volatility over 2010–16. The backtest charged only the daily rule for
commissions, spreads and market impact.

**Annual compound return**<br>
Daily 11.77% · Fixed 10.67% · Market 15.14%

**Worst drawdown**<br>
Daily −15.31% · Fixed −22.38% · Market −34.22%

**Annualized volatility**<br>
Daily 11.37% · Fixed 12.03% · Market 19.25%

**Sharpe ratio over cash**<br>
Daily 0.8275 · Fixed 0.7058 · Market 0.7058

At [five times the assumed trading costs](docs/market-case.md#who-pays-for-trading),
the daily rule still earned 11.50% a year, above the fixed mix’s 10.67%.
The study attributes the daily returns to the Kenneth R. French Data
Library. All three portfolios cover the same 2,198 sessions. Each
drawdown measures the decline from that portfolio's own peak.

<a id="how-much-did-each-portfolio-need-to-recover"></a>

A market loss of 34.22% leaves 65.78% of peak wealth. Getting back to
that peak takes a 52.02% gain. The daily rule needed 18.08% to recover
from its own worst decline. [Check the arithmetic for all three portfolios](docs/reproducibility.md#with-the-displayed-results-alone)
with the displayed numbers alone.

<a id="why-the-benchmarks-tie-on-sharpe"></a>

## The role of cash

The July 2026 report divided the mean of *total* daily returns by their
standard deviation and annualized the ratio. Its `sharpe` field gives
1.04 for the daily rule, 0.90 for the fixed mix and 0.83 for the market.

Subtract the daily cash return first and the two benchmarks tie. The
fixed mix earns a constant fraction of the market's excess return,
so its mean and standard deviation shrink in the same proportion.
The daily rule's estimated lead in Sharpe is **0.122**. The paired
95% interval runs from **−0.240 to +0.478** with blocks averaging
15 sessions.

A [separate test of four lookbacks](docs/reproducibility.md#two-different-questions)
compares average daily returns with the fixed mix. The adjusted
p-value was 0.4665. The backtest does not establish alpha.

## Install the verifier

Use Git and Python 3.12 in a fresh directory with a POSIX shell.
The package named Microalpha on PyPI belongs to another project.
This checkout selects the source, package metadata and license for a
revision that can replay the July 2026 study and calculate Sharpe over cash.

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

The help should list `--require-market`, `--input` and `--resample-seed`.
To check a complete report or an authorized local copy of the input,
follow the [replay instructions](docs/reproducibility.md).

<a id="separate-simulator"></a>

## Simulating orders and fills

The market study reads factor returns directly. For individual stocks,
a separate simulator sends prices to a strategy and fills its orders.

For stock simulations, repeat the installation in a fresh directory.
Replace the checkout line with `git checkout --detach origin/main`.
Record the revision with `git rev-parse HEAD`.

Use the current simulator for orders that span several quotes. The
old version could buy more shares today if a stock stopped trading
tomorrow. The engine now [sets each quantity when the order arrives](docs/leakage-safety.md#missing-quotes)
and records any shares left unfilled at the end of the test.

Two other checks matter when reading old results. An out-of-order
CSV could let a strategy [see a future price](docs/leakage-safety.md#prices-in-file-order).
A new deposit between tests could [look like a trading gain](docs/architecture.md#link-returns-across-accounts).

Exclude `artifacts/sample_flagship`, `artifacts/sample_wfv` and
`artifacts/sample_wfv_holdout` from performance comparisons. Those
reports predate checks on prices, stock selection and account balances.

The [MIT license](LICENSE) covers the code. Data providers set their own
terms. Codex implemented and tested the replay and simulator repairs
and prepared the accompanying analysis.
