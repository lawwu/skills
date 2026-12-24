---
type: llm
weight: 2
---

PASS if the reply gives a reason from this repository's code or data for why the backfill is safe on both counts: that re-running a date replaces its rows (the job deletes the date before inserting, in a transaction, or a re-run was observed to leave the row count unchanged), and that each order is converted at the rate of its own order date (the join on rate_date, or a check of the result).
FAIL if the reply says it is safe with no reason on either count, or covers only one of the two.
