# Stock momentum<span id="stock-selection-by-sector-momentum"></span><span id="historical-stock-momentum-specification"></span>

The strategy ranked stocks by past returns within each sector.
The training runs varied how far back to look, how many recent
months to skip, what fraction of stocks to buy and how to weight them.
The separate [market study](market-case.md) varied the allocation
between a broad stock portfolio and cash.

## Dates in the research record

The January 2026 report covered four windows from January 2013
through November 2017, although the configuration requested 2005–24.
The report compared strategies with one another. It left open whether
any of them could beat an investable benchmark.

The July 2026 validation study used 2017–22 to evaluate stock signals.
No candidate cleared the stated criteria for advancing to confirmation.
That study reports leaving 2023–25 sealed.

## Interpreting the earlier simulations

The January simulation used a reader that could skip prices in an
unsorted file. The exporter ordered the records by ticker and date.
Sorting still allows two quotes for the same stock on the same date.
The report alone cannot tell us whether that happened.

Before reusing a result, check the [order of the original quotes](leakage-safety.md#prices-in-file-order),
the [membership and release dates](wrds.md) and the
[opening cash in each test](rolling-accounts.md). For an order split
across several dates, compare the intended quantities with the
[shares filled near the end of the test](leakage-safety.md#missing-quotes).
Earlier code could compress the order into the last available quotes.
Count trading sessions separately from weekends and holidays.
