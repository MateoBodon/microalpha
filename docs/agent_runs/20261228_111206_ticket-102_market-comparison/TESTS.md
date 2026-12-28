# Comparison checks

The two [selected tests](COMMANDS.md) passed. The first sparse copy
omitted the replay reader and the replay test stopped with a missing
file. Adding the unchanged reader and its HTML template fixed the copy.
The public verifier rejected all 16 altered fields in the regression
test. Its help lists `--input`, `--require-market` and `--resample-seed`.

The strict build passed with MkDocs 1.6.1 and Material 9.8.3. It used
15 pages, two project assets and four theme assets. The checks found no
unexpected document reads. Pandoc and Chrome previews at 320, 390 and
1366 CSS pixels kept all labels with their figures. At the two phone
widths the previous table needed 138 and 68 extra pixels respectively.

All 12 values matched the previous table and [study](../../market-case.md).
The two return comparisons give 15.14 − 11.77 = 3.37 and
11.77 − 10.67 = 1.10 percentage points. The difference in drawdown
magnitudes is 22.38 − 15.31 = 7.07 points. The recovery example in the
[README](../../../README.md#how-much-did-each-portfolio-need-to-recover)
printed 18.08%, 52.02% and 28.83%. The installation block matches the
prior version and passed `bash -n`.

SKIPPED: Full local suite and daily market replay. This edit changes
documentation only. The tests above use repository fixtures and published
summary values.
