# Checks for a market report<span id="choose-a-check-by-the-evidence-you-have"></span>

Start with the calculation your records support. Each additional input
lets the verifier test an earlier step in the decision.

| Available material | Calculation |
| --- | --- |
| Published figures | [Compare the daily rule with both benchmarks](reproducibility.md#with-the-displayed-results-alone) |
| Original report | [Reconstruct positions, costs and returns](reproducibility.md#with-the-original-report) |
| Report and factor snapshot | [Check calibration and selection draws](reproducibility.md#with-the-report-and-its-matching-input) |
| Original snapshot alone | [Rebuild a temporary report in Python](api.md#with-the-original-input-alone) |

## Gross and net returns

The [cost model](market-case.md#who-pays-for-trading) reports an
annualized sum of daily charges and a separate difference between
compound annual returns. The original v1 summary gives enough
precision to check both numbers.

```bash
python3 - <<'PY'
sessions = 2198
summed_charges = 0.005422
gross, net = 0.118424, 0.117729
print(f"{summed_charges * 252 / sessions * 10000:.1f} bp")
print(f"{(gross - net) * 10000:.2f} bp")
PY
```

The first calculation gives **6.2 basis points a year**. The second
gives **6.95 basis points**. Subtracting the rounded percentages
from the front page loses precision.

<a id="inspect-fold-boundaries"></a>

## Independent accounts

For the separate simulator, [inspect the first mark of each account](rolling-accounts.md)
before reading a cumulative return. A funding change can create a
jump even when the positions lost money.
