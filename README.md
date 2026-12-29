# Microalpha

Microalpha compares two ways to limit the risk of holding US stocks.
One sets the stock allocation once and keeps the rest in cash. The
other estimates market volatility at each close and adjusts the next
day’s exposure.

From January 2017 through September 2025, a daily volatility target
earned **11.77% a year** after modeled trading costs. That put it
**1.10 percentage points ahead** of the fixed mix and **3.37 points
behind** the full market. The daily rule had the smallest drawdown.
The evidence for a lasting advantage is weak.

[Read the market study](https://mateobodon.github.io/microalpha/) ·
[Check the calculations](docs/reproducibility.md) ·
[Python examples](docs/api.md)

## How the portfolios compared

Both lower-risk portfolios aimed for 10% annual volatility. The daily
rule used the previous 21 sessions to set each day's market weight.
The fixed mix kept **62.5%** in stocks and the rest in cash, based on
volatility over 2010–16. The backtest charged only the daily rule for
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

The market study uses factor returns directly. A separate event
simulator tracks orders and fills. Its later revisions
[link independently funded test accounts](docs/architecture.md)
without treating a new deposit as profit. Those repairs postdate the
verifier revision above. Exclude `artifacts/sample_flagship` and
`artifacts/sample_wfv` from performance comparisons. Their earlier
reports can contain timing, membership and account errors.

The [MIT license](LICENSE) covers the code. Data providers set their own
terms. Codex implemented and tested the replay and simulator repairs
and prepared the accompanying analysis.
