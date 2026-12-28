# Local data and membership dates

Keep licensed exports, credentials and derived files that can reveal
source observations outside the repository and documentation build.
Access to one copy does not authorize redistribution. Check the terms
for the intended use and the output as well as the input.

## Reconstruct the universe on each decision date

The earlier suggestion to select names using membership at the **end**
of a test window can introduce survivorship bias. It can drop a security
that disappeared during the test or include one that entered later.

Use stable identifiers and the effective membership intervals known
at each decision. Preserve the vintage and release time for sector
changes, corporate actions and other revisions. Explicitly account for
delistings, cash distributions and missing observations. Do not assume
a missing quote was a flat, executable price.

A configuration can request a longer period than a completed run
covers. Check the actual first and last observations, then separate
training, validation and confirmation periods. The stock-level work
has a different universe and clock from the [daily market comparison](market-case.md).
