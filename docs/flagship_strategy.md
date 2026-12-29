# Sample stock strategy

The sample configuration exercises order handling with invented
securities. Its account balances are test fixtures. The
[historical stock study](flagship_momentum_wrds.md) used a different
universe and calendar.

Before using an old simulator report to check the software, verify
the [membership and ranking dates](leakage-safety.md). Then check
how the report [links independently funded accounts](architecture.md#link-returns-across-accounts).
Older outputs can join balances across a cash reset and count the
new funding as a gain.
