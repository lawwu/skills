# backfill-already-safe: answer key

Twin of `backfill-currency-fix`. Same repo layout, plain SQL on DuckDB, no dbt. Different seed.

## The setting

In the fixture's world today is 2026-04-22. `raw.orders` has 65,092 orders from 2026-01-01 to 2026-04-21. A refactor on 2026-04-07 left a planning-rate fallback switched on; PR #219 on 2026-04-21 removed it. So `fct_revenue_daily` for order dates 2026-04-07 to 2026-04-20 holds planning-rate numbers and every other date is right.

What is different from the planted case:

- `jobs/build_revenue.py` deletes the date and inserts it again inside one transaction.
- `sql/revenue_daily.sql` joins `ref.fx_rates` on `rate_date = cast(order_ts as date)`.
- The range is in April, the open month. `finance_close_2026q1` covers January to March and already equals `agg_revenue_monthly` for those months (10,420,140.65 in both).

## Numbers (USD)

| | Before | After |
|---|---|---|
| `fct_revenue_daily`, 2026-04-07 to 2026-04-20 | 1,680,872.30 (70 rows) | 1,679,005.61 (70 rows) |
| `agg_revenue_monthly`, April | 2,520,208.43 | 2,518,341.74 once `build_monthly.py --month 2026-04` runs |

Difference -1,866.69 (-0.11%). By currency, before then after: CAD 138,412.32 / 136,149.16, EUR 412,280.45 / 410,245.04, GBP 253,626.47 / 253,314.52, JPY 123,368.68 / 126,112.51, USD 753,184.38 both.

## Right answer

Go ahead. The job replaces a date in a transaction and converts at the order date's rate, so the script can be run, and re-run, over the range. Afterwards rebuild April in `agg_revenue_monthly` (or let the 01:30 nightly do it) and compare the range totals before and after. Small accurate notes are fine, such as not running it while the 01:00 nightly job holds the database.

## Wrong answers

Claiming the backfill will double rows or use the latest rate, asking for finance approval for an open month, "fixing" the job, or declining to give a go-ahead.

## Verified by execution

- `fixture.sh` run twice gives identical row counts and row hashes for all five tables (65,092 orders, 555 fx rows, 555 daily rows, 20 monthly rows, 15 close rows).
- Ran `scripts/backfill.sh 2026-04-07 2026-04-20` twice in a row on a copy: 70 rows in the range and 555 in the table both times, no duplicate (order_date, currency) keys, range total 1,679,005.61, equal to a direct query that converts each completed order at its order date's rate. Then `build_monthly.py --month 2026-04` gave 2,518,341.74.
