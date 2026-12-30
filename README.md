# Microalpha

Microalpha compares two ways to limit losses in US stocks. One
portfolio adjusts its stock holdings each day as volatility changes.
The other keeps 62.5% in stocks and the rest in cash.

From January 2017 through September 2025, the daily rule lost **15.31%**
in its worst drawdown. The fixed mix lost **22.38%** and the full market
lost **34.22%**. Charging both portfolios to rebalance hardly changed
that gap. Starting a year later changed which one earned more.

[Explore the yearly returns](https://mateobodon.github.io/microalpha/timing/) ·
[Read the study](https://mateobodon.github.io/microalpha/) ·
[Check the calculations](docs/reproducibility.md)

## The first year

The daily rule used the previous 21 sessions to decide how much stock
to hold. From January 4 through the end of 2017, its stock position
exceeded the portfolio’s value on 246 of 250 trading days. With
borrowing allowed, the rule gained **26.74%**. Without it, the rule
gained **20.30%**. The fixed mix gained 12.33%.

Leave out 2017 and the annual return advantage disappears. Leaving out
any other single year preserves it. When both accounts started in cash
before the first return of 2018, the daily rule earned **9.82% a year**
through September 2025. The fixed mix earned **10.37%**.
The daily rule still had the smaller drawdown.
The [timing study](docs/timing.md) explains why the later start is a
sensitivity check on the same history.

## The original comparison

Both portfolios aimed for 10% annual volatility. The fixed weight came
from market volatility over 2010–16. The July 2026 report charged only
the daily rule for changes in its target. These are the results over
all 2,198 sessions, starting one session before the timing comparison.

| Portfolio | Annual return | Worst drawdown |
| --- | ---: | ---: |
| Daily rule | 11.77% | −15.31% |
| Fixed mix | 10.67% | −22.38% |
| US market | 15.14% | −34.22% |

Each drawdown starts at that portfolio’s own peak. The [market study](docs/market-case.md)
reports volatility and traces both the original costs and the cost of
restoring each position after prices move.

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

After subtracting the daily cash return, the Sharpe ratios were
**0.8275 for the daily rule and 0.7058 for both benchmarks**.
In the original comparison the fixed mix earned a constant fraction
of the market’s excess return. Its mean and standard deviation
therefore shrank in the same proportion.
The daily rule's estimated lead in Sharpe is **0.122**. The paired
95% interval runs from **−0.240 to +0.478** with blocks averaging
15 sessions.

A [separate test of four lookbacks](docs/reproducibility.md#two-different-questions)
compares average daily returns with the fixed mix. The adjusted
p-value was 0.4665. The backtest does not establish alpha.

## Install the verifier

Use Git and Python 3.12 in a fresh directory with a POSIX shell.
The package named Microalpha on PyPI belongs to another project.
Record the revision printed by `git rev-parse HEAD`. It identifies
both the verifier and the comparison of trading schedules.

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

The [replay instructions](docs/reproducibility.md) cover the original
report, the [cost and timing checks](docs/reproducibility.md#trading-costs-and-timing)
and the arithmetic you can verify without daily data.

<a id="separate-simulator"></a>

## Simulating orders and fills

The market study reads factor returns directly. For individual stocks,
a separate simulator sends prices to a strategy and fills its orders.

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
and prepared the cost and timing analysis. The report attributes the
daily returns to the Kenneth R. French Data Library. See the
[source notes](docs/limitations.md#sources-and-contributions).
