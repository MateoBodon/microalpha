# Checks on the published definitions

The [documentation and replay tests](COMMANDS.md) passed in a sparse
checkout. The two selected test files ran 69 cases. The final
documentation, timing and cash checks also passed. These tests use
controlled fixtures. The financial comparisons below use the original
summary figures and saved verification results.

## Numerical checks

- The twelve figures in the [README](../../../README.md#how-the-portfolios-compared)
  match the aggregate report and cash comparison. The [benchmark example](../../reproducibility.md#with-the-displayed-results-alone)
  returned +1.10 and +7.07 percentage points for the fixed mix, then
  −3.37 and +18.91 points for the market.
- The study's annual compound returns before costs, after costs and
  at five times the charges round to 11.84%, 11.77% and 11.50%.
  The [cost example](../../examples.md#gross-and-net-returns) returned
  6.2 and 6.95 basis points.
- Both saved market verifications reproduce the existing interval SVG
  byte for byte. The responsive plot places the interval endpoints
  and estimate on the same scale as the original.
- The source revision pinned in the guide lists the same verifier
  options as the current revision. Missing reports and seed requests
  without an input failed as expected.

## Reading and interaction

MkDocs 1.6.1 and Material 9.8.3 built all 15 pages in strict mode.
Only the approved pages, stylesheet and interval SVG entered the
build from the project. The search index covers all 15 pages. The
previous heading targets remain available.

Chrome rendered the guide at 390 and 1366 CSS pixels and the six
main pages at 320. Checks covered the phone menu, keyboard controls,
search, command copying, links to individual sections and the separate
plot. A local Markdown preview also covered the README, simulator
diagram and supporting repository notes. Hosted rendering and
deployment require a separate check.

SKIPPED: Full repository suite, fresh network installation and daily
source replay. The study inputs, calculations and program code did not
change. The examples that need historical inputs were checked against
the code and saved results.

## Input validation

Python 3.12, mypy 2.5.0 and NumPy 2.6.0 reproduced the error on the
previous loader and accepted the revised loader. The documentation
and replay tests passed again. Nine further checks cover missing
and infinite values in each series and the date order of valid rows.
Black and Ruff accepted the changed Python files.

Using the same deterministic fixture with the old and new loader
gave identical bytes for all nine generated report files. The
receipt differed only in the hash of `market_case.py`. Hosted CI
separately checks the historical report against the tracked files.
