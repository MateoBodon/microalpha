# Checking the Sharpe intervals

Both saved reports cover 2,198 trading sessions. One verifies 2,178
decisions from the ledger alone. The other verifies all 2,198 with
the earlier input history. The comparison used the saved summaries
only.

## Estimates and receipt checks

- Both reports reproduced the published figure with its original
  script and receipt. With the revised script and that same receipt,
  each produced the revised SVG byte for byte. Only the title and
  description changed in the file.
- The estimate, rounded endpoints and plotted positions match both
  reports. All three 95% intervals include zero.
- The current receipt rejects both older summaries. The revised
  script also rejected changes to the session count, the number
  of verified decisions, the benchmark ratio and the block lengths.

## Reading the results

The strict MkDocs build and the [documentation and style checks](COMMANDS.md)
passed. The same 15 guide pages remain searchable. The local checks
covered the guide and a Markdown preview without the guide’s styles
at widths of 320, 390 and 1,366 pixels. The two larger views also
opened the SVG and followed the link to the separate selection test.

SKIPPED: The full test suite, a fresh replay of daily data and the
hosted views of this revision were outside the local review.
