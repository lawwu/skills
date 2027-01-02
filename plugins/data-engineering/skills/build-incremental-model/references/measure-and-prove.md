# Measure the source and prove the model

Queries for step 2 and the procedure for step 4. Table and column names are placeholders: `raw.orders` is the source, `order_id` the key, `updated_at` the event or change time, `_loaded_at` the load time. The SQL is written for DuckDB and was run there. The timestamp difference function is the part that changes by warehouse (`timestamp_diff` in BigQuery, `datediff` in Snowflake and Databricks).

Estimate each query before running it and bound it to a recent range on the source's partition column.

## Lateness

How long after its event does a row arrive, and how long is the tail?

```sql
select
    case when lag_hours < 1 then 'a. under 1h'
         when lag_hours < 6 then 'b. 1h to 6h'
         when lag_hours < 24 then 'c. 6h to 24h'
         when lag_hours < 72 then 'd. 1 to 3 days'
         when lag_hours < 168 then 'e. 3 to 7 days'
         else 'f. over 7 days' end as lag_bucket,
    count(*) as row_count,
    max(lag_hours) as max_lag_hours
from (
    select date_diff('hour', updated_at, _loaded_at) as lag_hours
    from raw.orders
    where _loaded_at >= timestamp '2026-01-01'   -- several weeks, bounded
) lags
group by 1
order by 1
```

Reading it:

- Measure over a range that includes a weekend, a month end and any known outage. Lateness measured on a quiet week understates the tail.
- A first load or a historical backfill shows up as huge lags. Exclude that load's range and say you did.
- Negative lags mean clock skew or an event time set in the future. Report them, they break any "greater than the maximum" filter.
- Choose the window from the tail and say what it leaves out: "a 3 day window covers 99.98% of rows, about 40 rows a day arrive later and wait for the monthly rebuild."
- With no load timestamp there is nothing to subtract. Ask whether the loader can add one (most can), or take two snapshots of a recent event-time range some hours apart and count what appeared in between.

## Key

```sql
select
    count(*) as row_count,
    count(distinct order_id) as distinct_keys,
    sum(case when order_id is null then 1 else 0 end) as null_keys
from raw.orders
```

`row_count` equal to `distinct_keys` with zero nulls means the key is unique in the source as stored. If the source is a log of row versions, more rows than keys is expected: the check is then that the model's deduplicated batch has one row per key, and that the ordering column picks a single latest version (two versions with the same timestamp make the choice arbitrary, add a tiebreaker).

For a composite key, concatenating columns hides nulls and collisions. Group by the columns instead:

```sql
select count(*) as duplicated_keys
from (select order_id, line_number from raw.order_lines group by order_id, line_number having count(*) > 1) d
```

## Mutability

When the source keeps versions (change data capture, an append-only load of updates):

```sql
select
    count(*) as keys_seen,
    sum(case when versions > 1 then 1 else 0 end) as keys_with_more_than_one_version,
    max(versions) as most_versions
from (select order_id, count(*) as versions from raw.orders group by order_id) k
```

When the source is updated in place there is no query that shows past changes. Use, in order of strength: the loader's documentation or settings; a comparison of the same event-time range in two snapshots or two backups; rows where `updated_at` is later than `created_at`. Then ask who else writes to the table, because a script that updates rows without touching `updated_at` is invisible to all three.

## Prove: replay, rerun, diff

The model has to be replayable: "now" is a variable, and the model reads nothing from the source loaded after it. The models in [patterns.md](patterns.md) take `as_of` for this. Pick two cut points from real load history, with the second batch containing a late row and a changed row. If the recent data has none, build a small fixture that does. A proof on data that never exercises the hard case is not a proof.

```bash
# In a development target. Each of these writes, so each is shown and approved first.
dbt run --select orders --full-refresh --vars '{as_of: "2026-01-03 00:00:00"}'   # initial build at cut 1
dbt run --select orders --vars '{as_of: "2026-01-04 00:00:00"}'                  # batch 2, incremental
dbt run --select orders --vars '{as_of: "2026-01-04 00:00:00"}'                  # the same batch again
# copy the result:  create table scratch.orders_incr as select * from dev.orders
dbt run --select orders --full-refresh --vars '{as_of: "2026-01-04 00:00:00"}'   # full rebuild, same source state
```

Then diff the copy against the rebuild:

```sql
select 'rows in full rebuild' as check_name, count(*) as n from dev.orders
union all
select 'rows in incremental', count(*) from scratch.orders_incr
union all
select 'only in full rebuild', count(*)
from (select * from dev.orders except select * from scratch.orders_incr) a
union all
select 'only in incremental', count(*)
from (select * from scratch.orders_incr except select * from dev.orders) b
union all
select 'duplicate keys in incremental', count(*)
from (select order_id from scratch.orders_incr group by order_id having count(*) > 1) c
```

Pass is: the two row counts equal, and the other three lines zero. `except` compares sets, so the duplicate-key line is what catches a row present twice.

Run on the fixture this skill was tested with (seven orders, the second batch holding two late rows, one update and one order that moved day), the models in patterns.md returned zero on all three lines, and a model filtered on `updated_at > (select max(updated_at) from target)` returned 2 rows only in the full rebuild: the two late ones.

Getting an honest diff:

- List the columns instead of `select *` when the model has columns that differ by construction (a `current_timestamp` audit column, a run id). Leave those out and say which.
- Floating point sums can differ in the last digits between a rebuild and a recompute. Round to the precision the data supports, or compare with a tolerance, and say so. Do not round away a real difference: check the size of the largest gap first.
- When the diff is not empty, pull ten differing keys and trace one through the source by hand. The table in SKILL.md maps the shape of the difference to its cause.
- Without dbt the procedure is the same: bound the source by load time at two cuts, run the load twice, rebuild from scratch at the second cut, diff.
- A source updated in place cannot be replayed from itself. Use a fixture, or two real runs a day apart followed by a scratch rebuild, and say which you did.

dbt unit tests can pin the filter (`is_incremental` overridden to true, with `this` given as an input). They check the rows the model selects for a run, not the table after the merge, so they complement this diff and do not replace it. The `audit_helper` package's `compare_relations` produces the same comparison if the project already uses it.

## Drift check in production

The same diff, bounded so it is cheap enough to schedule: one closed period, or a hash sample of keys.

```sql
-- recompute one closed month from source and compare with what the incremental table holds
select 'only in recompute' as check_name, count(*) as n
from (select order_date, orders, revenue from scratch.daily_revenue_recomputed
      except
      select order_date, orders, revenue from analytics.daily_revenue
      where order_date >= date '2026-11-01' and order_date < date '2026-12-01') a
union all
select 'only in incremental', count(*)
from (select order_date, orders, revenue from analytics.daily_revenue
      where order_date >= date '2026-11-01' and order_date < date '2026-12-01'
      except
      select order_date, orders, revenue from scratch.daily_revenue_recomputed) b
```

This query follows the diff above and was not run separately. Alert on any non-zero line. A drift check that has been zero for months is the evidence for rebuilding less often. One that is non-zero says which period to trace.
