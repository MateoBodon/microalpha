# Checks at the code revision

A local Python 3.12 run passed 217 tests. The licensed-data test was
deselected. Measured package coverage was 78.64% with 159 warnings.

A fresh sparse clone installed the pinned source on macOS arm64 with
Python 3.12.2, pandas 3.1.2 and NumPy 2.5.5. Nine code blocks from the
API, architecture and examples guides ran against this installation.
The rolling example reproduced all seven resets. All 32 displayed training
scores were zero. The simulation was used only to diagnose the bug.

The clean installation also regenerated the reader, the interval plot
and all 15 canonical market and Audit Lab files byte for byte. The market
comparison included a separate source and seed check. A generic Audit
Lab receipt correctly returned a hash-only result.

The browser check covered widths of 320, 390, 768 and 1,240 pixels and a
table with JavaScript disabled. The reader shows saved test results.
These checks do not establish that a new report is valid.

After the examples ran, the strict documentation build passed. Layout
checks covered twelve views at 320, 390 and 1,280 pixels. The guide uses
local system fonts. Charts link to the full-size SVGs. The sample
profiling command produced a readable Python profile.

The final code run after review passed 222 tests with one deselected,
159 warnings and 78.66% measured coverage. The original 15 files still
matched byte for byte. Four new failure cases were reproduced before
the fix and rerun after it.
