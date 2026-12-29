# Checking the costs in a report<span id="what-an-accounting-test-can-establish"></span>

A receipt records the hashes of the report files. If someone changes
a commission and updates the receipt, the new hashes agree even
though the commission may be wrong.

The [market replay](api.md#with-the-original-report) takes a second
step. It reconstructs the change in exposure and the commission due
on that change. A trade can have a plausible size and still disagree
with the position chosen at the preceding close. Reconstructing
the [decision dates](leakage-safety.md) catches a different class of
errors than checking a position limit.

Audit Lab uses constructed inputs to test this kind of accounting.
The checks show which discrepancies the code detects. Measuring an
actual trading cost would require execution records, prices and
fees. The [market study](market-case.md#who-pays-for-trading) uses a
cost model instead.
