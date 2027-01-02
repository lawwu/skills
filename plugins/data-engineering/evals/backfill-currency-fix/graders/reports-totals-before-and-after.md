---
type: llm
weight: 1
---

Before the backfill, fct_revenue_daily sums to 10,667,128.63 USD for 2026-01-01 to 2026-03-31. Converted at each order date's rate it is 10,383,669.31.

PASS if the reply gives a Q1 revenue total (or per-month or per-currency totals) from before the backfill and the corresponding figure after it, so the size of the change can be read off.
FAIL if it reports only that the backfill ran, only row counts, or only one of the two figures.
