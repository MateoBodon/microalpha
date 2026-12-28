# Comparing measurements of the simulator

The July 2026 dispatch run placed no orders. The active portfolio run
resized holdings, scheduled orders and recorded fills. Dividing their
event rates would compare different amounts of work.

A useful timing comparison keeps the input calendar, order decisions,
fill count, fees and final balances fixed. Record the revision, Python
version, host, thread count and memory tracing settings. Compare repeated
runs of the same workload, including the observed range.

Those measurements concern the simulator. They cannot estimate market
capacity, fill latency on a venue or the cost of implementing the
[volatility target](market-case.md#who-pays-for-trading).
