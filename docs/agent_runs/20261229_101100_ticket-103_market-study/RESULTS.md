# Market exposure and trading costs

The [guide](../../index.md) compares the daily rule with the fixed
mix and the full market on a common scale. The cost calculation now
shows the original return before charges and the result of multiplying
them by five. The [paired intervals](../../market-case.md#how-uncertain-is-the-difference)
remain separate from the test of mean returns over four lookbacks.

The [simulator diagram](../../diagrams/architecture.svg) follows the
order of events in strict daily mode. The historical momentum notes
distinguish a candidate ranking from an investable benchmark. The
earlier plots and reports remain in the archive. No new observations
or numerical results were added to a report.

[Local checks](TESTS.md) cover the edited guide. A documentation
build cannot establish redistribution rights for the historical
data or remove copies from source history. The known data restrictions
and timing assumptions still apply.

## NumPy 2.6 compatibility

[The first CI run](https://github.com/MateoBodon/microalpha/actions/runs/52504985163)
failed the type check on the factor loader. NumPy 2.6 expects an
array for the finite-value check. The loader now passes the two
numeric columns as one array and still rejects a missing or infinite
return in either column. No strategy, cost or inference rule changed.

The report receipt identifies the generator by its file hash. Only
that source hash changed in the receipt. The existing output hashes
remain the reference for the hosted regeneration check.
