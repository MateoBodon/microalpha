# Microalpha

**What did a smaller drawdown cost?** From January 2017 through September 2025,
a daily volatility target trailed the U.S. stock market by **3.37 percentage
points a year** in this backtest. Against a fixed mix of stocks and cash,
the same rule earned **1.10 points more** per year and cut the worst
drawdown by **7.07 points**.

[Market study](https://mateobodon.github.io/microalpha/market-case/) ·
[Calculations](docs/reproducibility.md) ·
[Full guide](https://mateobodon.github.io/microalpha/)

Both lower-risk portfolios aimed for 10% annual volatility. The daily
rule set its market exposure using the previous 21 sessions. The fixed
mix kept about 62.5% in the market, a weight estimated over 2010–16.
Only the daily rule paid modeled commissions, spreads and market impact.

## How the portfolios compared

The backtest covered 2,198 sessions. Each drawdown starts at that
portfolio’s own peak. Return and volatility are annualized.

**Worst drawdown**<br>
Daily −15.31%, Market −34.22%, Fixed −22.38%

**Compound return**<br>
Daily 11.77%, Market 15.14%, Fixed 10.67%

**Volatility**<br>
Daily 11.37%, Market 19.25%, Fixed 12.03%

**Sharpe over cash**<br>
Daily 0.8275, Market 0.7058, Fixed 0.7058

The study uses daily U.S. factor returns attributed to the Kenneth R.
French Data Library. Trading costs and the timing of each change in
exposure are assumptions of the simulation.

## Why the benchmarks tie on Sharpe

Subtract cash each day and the fixed portfolio earns a constant fraction
of the market's excess return. That fraction cancels when the mean is
divided by the standard deviation. The July 2026 release used **total**
returns in its `sharpe` field. That gave 1.04 for the daily rule, 0.83 for
the market and 0.90 for the fixed mix.

The daily rule led both benchmarks by 0.122 in Sharpe over cash. The paired
95% interval ran from −0.240 to +0.478 at a mean block length of 15
sessions. The interval includes zero. A [separate test](docs/reproducibility.md#two-different-questions)
of mean return against the fixed portfolio across four lookbacks gave
`p = 0.4665`. **This sample does not establish alpha.**

![The estimated Sharpe difference is positive. All three paired intervals include zero.](docs/assets/replay_intervals.svg)

## How much did each portfolio need to recover?

A loss of 34.22% leaves 65.78% of the previous peak. The gain needed
to recover is 34.22 divided by 65.78. The three rounded drawdowns imply
gains of **18.08%** for the daily rule, **52.02%** for the market and
**28.83%** for the fixed mix.

```bash
python3 - <<'PY'
for d in 15.31, 34.22, 22.38:
    gain = d / (100 - d)
    print(f"{gain:.2%}")
PY
```

## Install the verifier

The v0.3.0 study dates to 15 July 2026. The later revision below includes
the cash comparison. Use a fresh directory, Git and Python 3.12 in a POSIX
shell. The package named Microalpha on PyPI belongs to a different project.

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

Look for `--require-market`, `--input` and `--resample-seed`. This checkout
selects the code, package metadata and license for the working tree.
If you have an authorized local copy of the report or matching input,
[replay the study](docs/reproducibility.md). The guide explains what
each check can establish.

## Separate simulator

The revised simulator models orders, fills and independent test accounts.
These changes came after the verifier revision pinned above.
[How to link account returns](docs/architecture.md) explains why a new
deposit cannot count as a gain. Earlier reports under
`artifacts/sample_flagship` and `artifacts/sample_wfv` can mix timing,
membership or account errors with returns. Exclude both from performance
comparisons.

The [MIT license](LICENSE) covers the code. Data providers set their own
terms. Codex implemented and tested the replay and simulator repairs
and prepared this analysis. The original report keeps its definitions.
