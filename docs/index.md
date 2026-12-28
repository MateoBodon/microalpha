# What did a smaller drawdown cost?

From January 2017 to September 2025, the US market lost **34.22%**
in its worst decline. A rule that adjusted market exposure each day
lost **15.31%** in its own worst decline. Over the whole period, the rule
returned 11.77% a year after modeled trading costs. The market returned
15.14%.

That comparison leaves out a simpler choice. What if the investor had
just kept more money in cash?

| Portfolio | Worst drawdown | Annual compound return |
| --- | ---: | ---: |
| Volatility target | −15.31% | 11.77% |
| US market | −34.22% | 15.14% |
| Fixed 62.5% in the market | −22.38% | 10.67% |

The rule used the previous 21 sessions to target 10% annual volatility.
The fixed portfolio aimed for the same target using 2010–16 data.
Against that simpler choice, daily adjustments reduced the worst
loss by **7.07 percentage points** and added **1.10 points** to annualized
return. Neither benchmark paid trading costs in the simulation.

The comparison covers 2,198 sessions. The study identifies the Kenneth
R. French Data Library as the source of the daily US factor returns.

[How the rule worked and what it cost](market-case.md)

## Did changing exposure improve Sharpe?

After subtracting the daily cash return, the rule had an annualized
Sharpe ratio of 0.8275. Each benchmark scored 0.7058. The estimated gap of +0.122 has a
paired 95% interval of **−0.240 to +0.478** when resampled blocks
average 15 sessions. This history leaves room for either an advantage
or a disadvantage.

The July 2026 report used the mean and volatility of total returns.
[Why subtracting cash matters](market-case.md#why-both-benchmarks-have-the-same-sharpe)
explains why its fixed portfolio looked better than the market by
that measure. A [separate test across four lookbacks](reproducibility.md#two-different-questions)
found little evidence of a mean return advantage over fixed exposure
(`p = 0.4665`).

## Check the arithmetic

The market's worst loss left 65.78% of peak wealth. Recovering the
missing 34.22% required a gain of roughly 52.02% on that smaller base.
The target needed about 18.08% to recover from its own worst decline.
[Check the numbers](reproducibility.md#with-the-displayed-results-alone)
without downloading data. The calculation says nothing about how long
recovery took.

## Install the verifier

The study was released on 15 July 2026. This later revision can replay
its accounts and recompute Sharpe over cash. Use a POSIX shell with Git
and Python 3.12. Start in a fresh directory. The namesake package on PyPI is an unrelated third-party project.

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

The last command should list `--require-market`, `--input` and
`--resample-seed`. It checks the installation. The [reproduction
guide](reproducibility.md) covers a local report and an optional
matching input file. Use only files you have permission to process.

The [limits of the comparison](limitations.md) include the assumed timing
of the source data, costs and prices. The study is retrospective.
