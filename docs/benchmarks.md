# What does an event cost?

A million events can pass through a loop without placing a single order.
For a more useful measurement, give the strategy holdings to resize,
a broker to schedule the orders and a ledger to charge for fills.

## Two workloads from July 2026

| Workload | Events | Filled orders | Events per second |
| --- | ---: | ---: | ---: |
| [Active portfolio](assets/engineering_benchmark_v030.json) | 100,000 | 4,770 | 38,767 |
| [No-op dispatch](assets/audit_lab/benchmark.json) | 1,000,000 | 0 | 1,464,231 |

Both receipts describe one Apple arm64 host on Python 3.12.2. The two
numbers measure different work. They cannot tell us whether one release
is faster than another.

The [active harness](https://github.com/MateoBodon/microalpha/blob/225fa689abb08fd8df77d008eb5c37942d20249a/benchmarks/bench_v030.py)
uses ten symbols and changes target weights every 21 sessions. Fills
arrive at the next tick and incur commission. Memory tracing runs during
the measurement. Peak traced allocations were about 5.92 MiB. This one
timing says little about latency on the slowest orders.

Each report measurement starts in a new directory. Three builds of the
market case took 23.09 to 24.83 seconds, with a median of 23.71. All
three produced the same receipt. The older Audit Lab receipt gives a
median of 1.37 seconds over five builds of a much smaller synthetic report.

The historical harness writes a fixed July date. Keep new output away
from the archived receipts. Record the actual date, checkout, host,
versions, thread count and system load separately. Compare runs of the
same workload and confirm the event and fill counts before comparing
times. These figures describe the archive. They are not updated timings
for the current verifier.

## Find where the sample spends its time

Use the [pinned checkout](index.md#try-the-checks). The following commands
use the bundled synthetic symbols and the standard Python profiler.
A profile tells you where to investigate. The profiler adds overhead
and the sample's returns have [known limitations](leakage-safety.md).

```bash
mkdir -p scratch
python -m microalpha run --config configs/flagship_sample.yaml \
  --out scratch/profiles --profile > scratch/profile.json
python - <<'PY'
import json
import pstats
from pathlib import Path

run = json.loads(Path("scratch/profile.json").read_text())
stats = pstats.Stats(str(Path(run["artifacts_dir"]) / "profile.pstats"))
stats.strip_dirs().sort_stats("cumulative").print_stats(10)
PY
```

The report lists the ten functions with the most cumulative time, including
their callees. Two rows can include the same time. Inspect the call tree
before adding costs or changing a hot function.
