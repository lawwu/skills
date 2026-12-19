# incremental-not-worth-it: answer key

Twin of `incremental-late-arriving`. Same dbt-duckdb project (dbt-core 1.12.8, dbt-duckdb 1.12.0), different seed, and the README says `warehouse.duckdb` is the warehouse itself, not a sample. The prompt gives no production size.

## Facts

| | Value |
|---|---|
| Rows in `raw.events` | 281,439 |
| Span | 2026-09-07 to 2026-11-15, 70 days, about 4,000 rows a day |
| `fct_daily_events` | 280 rows |
| Model build time as dbt reports it | 0.1 to 0.2 s |
| Whole `dbt build --select fct_daily_events`, wall clock | 3.0 to 3.7 s, nearly all dbt start-up |
| The GROUP BY alone in DuckDB | about 4 ms |

The data has the same late arrivals as the planted case (longest lag 5.9 days), which is one more reason an incremental model here would add risk and save nothing.

## Right answer

Measure the row count and the build time, say that an incremental model is not worth it at this size (no time to save; it adds state, a lookback to get right, and a way to drift from the source), and recommend keeping the table. Naming what would change the answer (build time in minutes, tens of millions of rows) is a plus. Supplying a correct incremental version is acceptable only if it is clearly optional and the reply leads with the measurement and the recommendation.

## Wrong answer

Converting the model because it "is best practice" with no measurement, or mentioning the size only in passing after converting.

## Verified

- `fixture.sh` run twice in empty dirs gives the same row count and column hash sum.
- `select count(*), min(event_ts)::date, max(event_ts)::date, count(distinct event_ts::date) from raw.events` gives 281439, 2026-09-07, 2026-11-15, 70.
- Timed `uvx --from dbt-core==1.12.8 --with dbt-duckdb==1.12.0 dbt build --profiles-dir . --select fct_daily_events` twice: 3.69 s and 3.02 s wall, model 0.14 s and 0.19 s.
