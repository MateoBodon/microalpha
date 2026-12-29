# Historical stock panel

The old inventory recorded 936 symbol files with price and volume
observations spanning January 2005 through December 2024. Coverage
varies by symbol. That date range does not establish which companies
belonged to the index on any given date. The [US market study](market-case.md)
uses a separate factor series.

## Volume and execution

The inventory flagged missing volume for 19 symbols and nonpositive
values for 10. These groups can overlap. The historical enrichment
script fills gaps and clips invalid values. Neither operation recovers
observed trading volume. Flag affected rows before estimating
participation, liquidity or execution costs.

## Membership and delistings

Use the [membership intervals known at the decision date](wrds.md)
and account for what existing positions received at delisting. Simply
removing securities that disappeared later can bias the result toward
survivors.

Check the terms for any authorized source copy before processing or
sharing the data. The project's software license covers the code.
