# Stock prices in chronological order

Reject malformed CSV calendars before replay. Check that changing a
future quote cannot change an earlier price history, decision or fill.
Preserve the strict daily calendar rules and distinguish the stock
simulator from the market study.

[Ticket 105](../../CODEX_SPRINT_TICKETS.md#ticket-105--stock-prices-in-chronological-order) ·
[Decision timing](../../leakage-safety.md#prices-in-file-order) ·
[Accounts](../../architecture.md#trace-one-decision)
