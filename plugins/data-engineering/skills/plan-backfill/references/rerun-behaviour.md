# What a second run does to existing rows

Read the write, then find its row here. The examples rebuild `analytics.daily_revenue` for 5 to 9 March 2026 after a fix that excludes test orders. Ranges are half-open: `>= start and < end`.

## Plain SQL and scripts

| The write | On a re-run over a range that has rows | Safe to re-run |
|---|---|---|
| `INSERT INTO ... SELECT`, a load with append disposition | Adds a second copy of every row | No |
| `MERGE` on a key: update when matched, insert when not | Updates and adds. Rows the new logic no longer produces stay | Only when the fix cannot remove rows |
| `MERGE` whose key includes a run id or load timestamp | Every run is a new key, so it behaves as an append | No |
| Delete the range and insert, in one transaction | Replaces the range | Yes |
| Overwrite of named partitions | Replaces those partitions, including ones that come back empty | Yes |
| Build a new table and swap it in | Replaces everything in the new table | Yes, if the new table holds all history |
| `CREATE OR REPLACE TABLE` with a range filter in the query | Drops every row outside the range | No. This is the costly one |
| `TRUNCATE` then insert, without a transaction | Readers see an empty table, and a failure leaves it empty | No |

Replace a range in one transaction:

```sql
begin;
delete from analytics.daily_revenue
where order_date >= date '2026-03-05' and order_date < date '2026-03-10';
insert into analytics.daily_revenue
select order_date, customer_id, count(*) as orders, sum(amount) as revenue
from raw.orders
where kind <> 'test'
  and order_date >= date '2026-03-05' and order_date < date '2026-03-10'
group by 1, 2;
commit;
```

The delete filter and the select filter are the same predicate on the same column. When they differ (delete by `order_date`, select by `loaded_at`), rows are lost or doubled at the edges.

Where multi-statement transactions are not available or not wanted, one statement does the same:

```sql
merge into analytics.daily_revenue t
using (
  select order_date, customer_id, count(*) as orders, sum(amount) as revenue
  from raw.orders
  where kind <> 'test'
    and order_date >= date '2026-03-05' and order_date < date '2026-03-10'
  group by 1, 2
) s
on false
when not matched by source
  and t.order_date >= date '2026-03-05' and t.order_date < date '2026-03-10' then delete
when not matched then insert values (s.order_date, s.customer_id, s.orders, s.revenue);
```

`WHEN NOT MATCHED BY SOURCE` is not in every warehouse's `MERGE`. Check the dialect before proposing it.

## dbt

| Materialization or strategy | On a re-run | For a backfill |
|---|---|---|
| `table`, `view` | Rebuilt whole from current inputs | Safe to re-run. Check step 3, and source retention |
| `incremental`, `append` | Duplicates | Change the strategy, or delete the range first in the same approved run |
| `incremental`, `merge` or `delete+insert` with `unique_key` | Replaces the keys the new result contains. Keys that vanish under the fix stay | Fine when the fix only changes values |
| `incremental`, `insert_overwrite`, partitions taken from the result | Replaces the partitions the new result contains. A partition whose corrected result is empty keeps its old rows | Name the partitions statically when a period can come back empty |
| `incremental`, `microbatch` (dbt 1.9 and later) | Each batch replaces itself | `dbt run --select <model> --event-time-start "2026-03-05" --event-time-end "2026-03-10"`. Both flags are required. One query per batch |
| `snapshot` | Records today's state as a new version | Cannot be backfilled. History never captured is gone |

Things to read in the model before choosing:

- **The `is_incremental()` filter.** With `where ts > (select max(ts) from {{ this }})`, a plain run skips the past. A backfill needs the range passed in, usually with `--vars` that the filter honours. If the model has no such variable, adding one is the change to propose.
- **`--full-refresh`.** It drops and rebuilds all history from the sources as they are now. It is right only when the sources hold the full history and every as-of-today input is acceptable for every date. Check for `full_refresh: false` on the model, which means someone already decided it is not.
- **Microbatch upstreams.** dbt filters an upstream to the batch only when that upstream has `event_time` configured. One without it is read whole and as of today in every batch.
- **Selection.** `--select <model>+` re-runs children with their own incremental filters, which will skip the past for the reason above. Give each incremental child the range too.

## Orchestrators

- **Airflow.** Clearing a past run re-executes its tasks with that run's data interval. That reprocesses the past only if the task's query uses the interval parameters. A task that calls `datetime.now()` or `current_date` reprocesses today, once per cleared run. Airflow 3 creates a range with `airflow backfill create --dag-id <dag> --from-date <d1> --to-date <d2> --reprocess-behavior completed --max-active-runs <n>`. The reprocess behaviour decides whether runs that already succeeded are run again, so set it. Airflow 2 uses `airflow dags backfill`. Do a dry run first and show its list of runs.
- **Dagster.** A partitioned asset backfill re-materializes the chosen partitions. Whether that replaces or appends is still the asset's own write, so step 2 applies.
- **Either.** A re-run fires everything in the task: notifications, exports, pushes to other systems, calls to paid services. Read the task list for the range and say which are skipped.
- **Concurrency.** Cap parallel runs. Many days at once against one table hit DML and partition limits and compete with the scheduled run.

## Before-state and rollback

Take the copy before the first write, as an approved statement:

```sql
create table scratch.daily_revenue_before as
select * from analytics.daily_revenue
where order_date >= date '2026-03-05' and order_date < date '2026-03-10';
```

A zero-copy clone or a table snapshot is cheaper where the warehouse has one. The rollback is the replace statement above with the before-copy as its source:

```sql
begin;
delete from analytics.daily_revenue
where order_date >= date '2026-03-05' and order_date < date '2026-03-10';
insert into analytics.daily_revenue select * from scratch.daily_revenue_before;
commit;
```

Rolling back the parent does not roll back children that were rebuilt from it. Either copy each child's range too, or rebuild the children again after the rollback, and say which.
