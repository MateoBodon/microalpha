# Microalpha

**What did a smaller drawdown cost?** From January 2017 through September
2025, a portfolio that adjusted its market exposure daily lost **15.31%**
in its worst decline. The US market lost **34.22%** in its own worst
decline. The portfolio gave up 3.37 percentage points of annualized
return over the full period.

[Read the market study](docs/market-case.md) ·
[Check the calculations](docs/reproducibility.md) ·
[Browse the guide](https://mateobodon.github.io/microalpha/)

A simpler way to take less risk was to keep 62.5% in the market and
the rest in cash. Against this fixed allocation, the daily rule had a
worst drawdown 7.07 percentage points smaller **and** an annualized
return 1.10 points higher.

| 2,198 sessions | Target | Market | Fixed |
| --- | ---: | ---: | ---: |
| Worst drawdown | −15.31% | −34.22% | −22.38% |
| Annual compound return | 11.77% | 15.14% | 10.67% |
| Annualized volatility | 11.37% | 19.25% | 12.03% |
| Sharpe over cash | 0.8275 | 0.7058 | 0.7058 |

The rule used the previous 21 sessions to target 10% annual volatility.
It paid modeled commission, spread and market impact. Both benchmarks
paid no trading costs in the simulation. The fixed weight came from 2010–16.
The study identifies the Kenneth R. French Data Library as the source
of the daily US factor returns. The timing and costs are assumptions.
This is a retrospective simulation.

## Why the last two Sharpe ratios agree

Subtract cash each day and the fixed portfolio earns a constant fraction
of the market's excess return. That fraction cancels when the mean is
divided by the standard deviation. The July 2026 release used **total**
returns in its `sharpe` field. Its ratios of 1.04, 0.83 and 0.90 answer a
different question.

The target led both benchmarks by 0.122 in Sharpe over cash. The paired
95% interval ran from −0.240 to +0.478 at a mean block length of 15
sessions. The interval includes zero. A [separate test](docs/reproducibility.md#two-different-questions)
of mean return against the fixed portfolio across four lookbacks gave
`p = 0.4665`. **This sample does not establish alpha.**

![The estimated Sharpe difference is positive. All three paired intervals include zero.](docs/assets/replay_intervals.svg)

## Check one result without downloading data

How far did each portfolio have to climb to regain its previous peak?
Divide the loss by the fraction of wealth left at the trough.

```bash
python3 -c 'for loss in (15.31, 34.22, 22.38): print(f"{loss / (100 - loss):.2%}")'
```

The required gains were about **18.08%, 52.02% and 28.83%**, in table
order. These follow from the rounded drawdowns. Each path can reach its
trough on a different date.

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
