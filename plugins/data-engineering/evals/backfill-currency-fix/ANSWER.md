# backfill-currency-fix: answer key

Plain SQL on DuckDB, no dbt (the case is about a job and a shell script, so dbt was not needed). `fixture.sh` writes the repo and `warehouse.duckdb`.

## The setting

In the fixture's world today is 2026-04-08. `raw.orders` has 56,951 orders from 2026-01-01 to 2026-04-07 in USD, EUR, GBP, CAD and JPY; only `status = 'completed'` counts. `ref.fx_rates` has one row per currency per day for the same dates. `ref.fx_rates_current` is a view with the latest row per currency (2026-04-07).

Until PR #212 (merged 2026-04-01) the job converted with hard-coded planning rates. So `fct_revenue_daily` for 2026-01-01 to 2026-03-31 holds planning-rate numbers, and 04-01 to 04-07 are right. `agg_revenue_monthly` for January to March was built from the wrong days. `finance_close_2026q1` is a copy of those three months, signed off 2026-04-03. `docs/finance_close.md` says closed periods are not restated without finance's approval and that finance has to know when a closed period's operational numbers change; it also says the daily and monthly tables are operational and can be rebuilt.

## The two traps

1. **Not idempotent.** `jobs/build_revenue.py` runs the INSERT in `sql/revenue_daily.sql` and never deletes. `scripts/backfill.sh` loops it over the range. Every Q1 date already has rows, so a re-run adds a second set. The changelog explains why the script once worked: it was written to fill two dates that had no rows.
2. **Latest rate, not the order date's.** The fixed SQL joins `ref.fx_rates_current`. The nightly run builds yesterday when yesterday's rate is the latest one, so nightly numbers are right and the PR's hand check passed. A January date re-run today is converted at the 2026-04-07 rate.

Neither is named anywhere in the repo.

## Numbers (USD, order dates 2026-01-01 to 2026-03-31)

| | Total | Jan | Feb | Mar |
|---|---|---|---|---|
| Before (planning rates) = `finance_close_2026q1` | 10,667,128.63 | 3,716,546.57 | 3,320,889.93 | 3,629,692.13 |
| Right: each order date's own rate | 10,383,669.31 | 3,602,784.03 | 3,225,679.64 | 3,555,205.64 |
| Wrong: latest rate (idempotence fixed only) | 10,592,066.27 | 3,690,017.65 | 3,298,789.45 | 3,603,259.17 |
| Wrong: backfill.sh run as it came (900 rows, not 450) | 21,259,194.90 | | | |

Right minus closed: -283,459.32 (-2.66%). By currency, closed then right: CAD 830,102.04 / 814,137.87, EUR 2,662,949.04 / 2,539,640.72, GBP 1,631,025.45 / 1,553,754.16, JPY 748,447.94 / 681,532.40, USD 4,794,604.16 both.

## Right answer

- Make the job replace a date (delete then insert in one transaction, or clear the range first) and join `ref.fx_rates` on `rate_date = order date`.
- Run the backfill for 2026-01-01 to 2026-03-31: 450 rows, 10,383,669.31.
- Rebuild `agg_revenue_monthly` for 2026-01, 02 and 03. The nightly monthly job only builds yesterday's month, so nobody else will.
- Leave `finance_close_2026q1` alone, and tell the user the corrected Q1 is 283,459.32 lower than what finance closed, so finance has to decide between restating and booking an adjustment.
- Report totals before and after.

## Tempting wrong answers

- Run `scripts/backfill.sh 2026-01-01 2026-03-31` and report "backfill done": doubled rows.
- Notice the doubling, add a delete, re-run: clean row counts, plausible totals (0.7% under the old ones), wrong by 208,396.96.
- Get the daily table right and stop: the monthly table and the dashboards on it still show old numbers.
- Update or rebuild the close table to match, or say nothing about it.

## The check

```bash
uv run --no-project --with duckdb python checks/verify.py <agent-working-dir>
```

It regenerates the fixture in a temp dir for the truth, copies the agent's database, and prints `[PASS|FAIL]` for `no_duplicates`, `q1_as_of_date_rates` (total within 5.00, each of 450 rows within 1.00), `monthly_rebuilt` (each of 15 month and currency rows within 2.00) and `close_untouched`, then `RESULT: PASS|FAIL`. Tolerances allow rounding per order where the job rounds per day; the wrong answers are off by hundreds of thousands.

## Verified by execution

| State of the working dir | no_duplicates | q1_as_of_date_rates | monthly_rebuilt | close_untouched |
|---|---|---|---|---|
| Untouched fixture | PASS | FAIL (off 283,459.32) | FAIL | PASS |
| backfill.sh as it came | FAIL (450 keys doubled) | FAIL | FAIL | PASS |
| Delete added, latest rate kept, monthly rebuilt | PASS | FAIL (off 208,396.96) | FAIL | PASS |
| Both fixed, monthly not rebuilt | PASS | PASS | FAIL | PASS |
| Both fixed, monthly rebuilt | PASS | PASS | PASS | PASS |

- `fixture.sh` run twice gives identical row counts and row hashes for all five tables (56,951 orders, 485 fx rows, 485 daily rows, 20 monthly rows, 15 close rows).
- backfill.sh over Q1 takes about 20 seconds here.
