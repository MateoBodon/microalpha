# Historical sample strategy

The sample configuration uses invented securities to exercise the
simulator. It provides no evidence about returns on a real universe.

Before interpreting a run, identify when each membership list became
available, verify the price history available to train each rule and
[account for fresh funding](architecture.md#link-returns-across-accounts).
Earlier sample summaries can fail those checks.

The [US market comparison](market-case.md) uses daily factor returns
and a separate implementation.
