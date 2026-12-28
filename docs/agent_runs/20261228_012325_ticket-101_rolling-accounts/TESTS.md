# Evidence at the source revision

- Python 3.12 passed 420 tests and three subtests with 82.50% package
  coverage. One licensed-data test was excluded. The 12 warnings concerned
  a legacy commission alias and pandas behavior in earlier reporting code.
- Ruff, Black and isort passed. Mypy checked the 22 edited package
  modules with `--follow-imports=skip`. That check excludes imported code.
- A clean Python 3.12.2 install on macOS arm64 used NumPy 2.5.5 and
  pandas 3.1.2. The public CLI and the four sample Make commands ran.
  Both reports left test copies at the old summary paths unchanged.
- The independent strategy calculation checked 7,616 training returns,
  630 test returns and 260 fills across the two execution rules. A
  separate replay followed all 495 daily marks and 32 fills in the
  continuous example. These are software checks on invented prices.
- Every one of the 11,200 ordered training maxima matched to within
  1e−10. The largest observed difference was below 1e−14. Reordering
  two unequal draws within one window preserved the p-value and failed
  the order check.
- The calendar test matched 225 earlier test observations. A separate
  reconstruction checked the other 105 observations and 44 fills.
  The final dates overlap the longer example. Keep them out of
  financial holdout claims.
- The first comparison test failed because the daily report omitted the
  passive path. The near-flat cost test failed as well. The next tests
  exposed a stale table on direct regeneration and false precision in
  the resampled ratios. All four checks now pass. Altering or removing
  the control file stops the report before it overwrites the old one.
- The reader reproduced byte for byte. Browser checks included all
  315 dates in both chart modes, six restarts, 14 information dates,
  keyboard input, eight viewport widths and a JavaScript-free view.
- Ten market files and five Audit Lab files matched the earlier
  published receipts. The optional timing log is outside those receipts.

In the final sparse checkout, the 42 focused tests passed with the
installed package. Running the guide examples and the five API and
scheduling snippets preserved the hashes of 140 output files from the
first pass. The documentation build passed in strict mode. The local
layout check covered 14 pages at 320, 390 and 1,280 pixels. A separate
README preview used light and dark themes.

The first mobile check missed a number that wrapped inside its cell.
A second pass caught a cropped header at 320 pixels. After reorganizing
the borrowing table and shortening labels, the five-width review checked
75 table views from 320 to 1,280 pixels. No tested word or amount split
inside a cell. No column was clipped.

The tests do not verify live liquidity, the quality of any external
price history or performance under a continuous rebalancing policy.
