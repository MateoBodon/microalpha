# Microalpha

The [US market study](docs/market-case.md) compares three ways of
taking market risk. The [reproduction guide](docs/reproducibility.md)
distinguishes an arithmetic check, a replay of a complete report
and a replay with the original input. A file hash alone cannot tell
whether the financial calculations are correct.

## What the code does

- The market generator and verifier use daily US factor returns. The
  published comparison is historical. Costs and data availability
  depend on assumptions.
- The separate event simulator processes prices, orders and fills.
  Its [rolling accounts](docs/architecture.md) start each test with
  fresh cash. A linked return must exclude that funding change.
- The stock research covered a separate validation period. The
  [July 2026 record](docs/portfolio_evidence_2026-07-11.md) explains
  why no candidate advanced to its confirmation period.

Use the [source installation](README.md#install-the-verifier) to
check the market study. For simulator changes use the corresponding
source revision and run the applicable tests. Keep constructed test
cases separate from market evidence.

## Data and scope

Keep licensed exports and credentials outside the repository. The
code license does not grant permission to share data. See the
[handling notes](docs/wrds.md) before using local records.
This research software has no brokerage connection. A retrospective
comparison cannot establish a live trading advantage.
