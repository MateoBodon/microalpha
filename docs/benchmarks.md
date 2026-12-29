# Timing an event simulator<span id="comparing-measurements-of-the-simulator"></span>

The July 2026 dispatch run processed events without placing orders.
The active portfolio run also resized holdings, scheduled orders and
recorded fills. Dividing the two event rates would attribute the
different workloads to a change in speed.

A useful comparison starts with the same calendar, market events and
order decisions. Check the fill count, fees and final balances before
comparing elapsed times. A faster run that drops a scheduled fill has
done less work.

Record the revision, Python version, host, thread count and memory
tracing settings alongside repeated timings and their range. The
historical harness writes a fixed July date. Use the actual time of
the measurement when recording a new run.

These measurements describe [simulator throughput](architecture.md).
They cannot estimate order latency on a venue, market capacity or
the [cost of changing exposure](market-case.md#who-pays-for-trading).
