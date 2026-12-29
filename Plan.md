# Research design and decisions

Microalpha has three distinct lines of work. They share a concern
with timing, but the evidence for one cannot validate another.

## Managing market exposure

The [US market study](docs/market-case.md) asks whether adjusting the
stock weight every day helped compared with keeping a fixed share in
stocks. The comparison attributes the returns to a daily market factor
and charges the changing allocation for trading. The
[replay](docs/reproducibility.md) checks the same history. An independent
test of the strategy would require observations outside that history.

## Selecting stocks

The [stock research protocol](docs/PLAN_OF_RECORD.md) sets out how to
separate candidate selection from a final evaluation. Its proposed
targets describe the original research plan. For the actual decisions,
read the [July 2026 validation record](docs/portfolio_evidence_2026-07-11.md).
The strongest result still fell short of its required threshold, so
the confirmation period stayed closed.

## Executing orders and measuring returns

[Strict daily execution](docs/architecture.md#trace-one-decision)
separates the time of a decision from the time an order fills.
[Account linking](docs/rolling-accounts.md) separates investment
returns from changes in funding. Both are properties to check in a
simulation before interpreting its performance.

The [change history](CHANGELOG.md) records released features and
subsequent repairs. The earlier planning draft, including its proposed
experiments and software milestones, remains in Git history at
`35f1edc:Plan.md`.
