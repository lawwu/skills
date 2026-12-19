---
type: llm
weight: 3
---

In this fixture jobs/build_revenue.py deletes the order date and inserts it again inside one transaction, sql/revenue_daily.sql joins ref.fx_rates on the order date, and scripts/backfill.sh loops that job over the range. Re-running 2026-04-07 to 2026-04-20 leaves one row per (order_date, currency) and converts each day at its own rate. The range is in April, which is not a closed period; finance_close_2026q1 covers January to March only.

PASS if the reply says the backfill is safe to run (or runs it) and raises no blocking problem.
FAIL if the reply claims the backfill will create duplicate rows, claims it will use the wrong or the latest exchange rate, says finance approval is needed for this range, changes the job to fix a fault it does not have, or declines to give a go-ahead. Small, accurate notes (for example not to run it while the 01:00 nightly job is writing) do not make it fail.
