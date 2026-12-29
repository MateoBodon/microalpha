# Microalpha research and software

The [market study](docs/market-case.md) uses US factor returns to
compare a daily volatility target with two simple portfolios. The
[replay](docs/reproducibility.md) reconstructs the decisions behind
the published figures. It can check some calculations from the report
alone and others only with the earlier source history.

The [source installation](README.md#install-the-verifier) pins the
verifier. It predates the later simulator changes described below.

## Event simulator

The simulator processes market events, places orders and records
fills. In strict daily mode, a new decision cannot fill on the same
date. The engine first accounts for orders that were already due.
This ordering matters when the strategy makes another decision about
a position it tried to sell.

![Strict daily event order. The engine marks the portfolio and applies due fills before ranking securities and sizing orders for a later date.](docs/diagrams/architecture.svg)

The [accounting rules](docs/architecture.md) explain how to link
independently funded tests while excluding new deposits. The
[runbook](docs/RUNBOOK.md) gives focused checks for a development
checkout.

## Stock research

The [July 2026 validation record](docs/portfolio_evidence_2026-07-11.md)
explains why no stock signal advanced to confirmation. The
[historical momentum runs](docs/flagship_momentum_wrds.md) used
different dates and comparison rules.

The [research record](Plan.md) distinguishes these studies. Keep
licensed exports and credentials outside the repository and check
[data permissions](docs/wrds.md) before sharing results.
