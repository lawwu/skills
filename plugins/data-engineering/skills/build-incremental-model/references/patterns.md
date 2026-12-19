# Patterns: filter, write strategy, deletes, schema changes

Read at step 3, and at step 5 for schema changes. The two dbt models below were run with dbt-duckdb over two batches and a rerun and matched a full rebuild row for row. On another warehouse the interval syntax and the strategy names change, so check the adapter's page for incremental strategies before using them, and confirm pruning there.

## Which strategy for which source

| What step 2 found | Filter | Write |
|---|---|---|
| Rows never change, load timestamp exists | Load time after the high-water mark, minus an overlap | Merge or delete+insert on the key. Append only if no run is ever retried and there is no overlap |
| Rows updated, and a load or change timestamp every writer maintains | Same | Merge or delete+insert on the key, batch deduplicated to the latest version |
| Only an event timestamp | Fixed window of whole partitions, at least the measured maximum lateness | Replace those partitions (`insert_overwrite`, or delete+insert on the partition column) |
| Aggregate over any of the above | Periods touched by changed rows | Recompute and replace whole periods |
| Rows updated in place with no trustworthy change column | None is correct | Stay a full table, or capture changes first (dbt snapshot, change data capture) and build on that |
| Hard deletes | See Deletes | See Deletes |

The overlap covers rows whose load timestamp was assigned before their transaction committed, so they became visible after a later run had already passed that timestamp. Size it from how the loader stamps rows. An hour is generous for most batch loaders. The overlap is why the write has to be idempotent.

## Row-level model

```sql
{{ config(materialized='incremental', incremental_strategy='delete+insert',
          unique_key='order_id', on_schema_change='fail') }}

{% set as_of = var('as_of', run_started_at.strftime('%Y-%m-%d %H:%M:%S')) %}
{% set watermark = none %}
{% if is_incremental() and execute %}
  {% set watermark = run_query('select max(_loaded_at) from ' ~ this).columns[0][0] %}
{% endif %}

with versions as (
    select *, row_number() over (partition by order_id order by _loaded_at desc) as rn
    from {{ source('raw', 'orders') }}
    where _loaded_at <= cast('{{ as_of }}' as timestamp)
    {% if watermark %}
      and _loaded_at > cast('{{ watermark }}' as timestamp) - interval '{{ var("overlap_minutes", 60) }}' minute
    {% endif %}
)
select order_id, order_date, amount, status, updated_at, _loaded_at
from versions
where rn = 1
```

What each part is for:

- `run_query` reads the high-water mark in its own statement, so the main query filters on a literal and the warehouse can prune. It also means the model resumes from where it stopped after an outage of any length.
- `as_of` makes "now" a variable. In production it is the run's start time. In the proof it replays history.
- The upper bound `_loaded_at <= as_of` stops a run from reading rows that are still arriving, which the next run would otherwise both skip and need.
- `rn = 1` leaves one row per key, so the write cannot produce duplicates from the batch.
- If the source is partitioned by event date and not by load time, the load-time filter does not prune it. Add a bound on the partition column as well, as wide as the measured maximum lateness: `and order_date >= <watermark date> - <max lateness>`. Rows later than that are the ones you have agreed to leave to the rebuild.

**Merge on a large target.** A merge has to find matching keys in the target and can scan all of it, which is the usual reason an incremental run costs as much as a full one. dbt's `incremental_predicates` adds a filter on the target side (for example, only the last N days of partitions). That N is a correctness setting, not only a cost one: an update to a row older than N finds no match and is inserted as a duplicate. Set it from the measured lateness and update pattern, and keep the duplicate-key check in the drift check.

**dbt microbatch** (dbt 1.9 and later) splits runs into time batches and replaces each batch. It filters on event time with a `lookback` count of batches, so it is the "only an event timestamp" row above: set `lookback` from the measured lateness, and rows later than that are missed. Check the adapter supports it.

## Aggregate model

```sql
{{ config(materialized='incremental', incremental_strategy='delete+insert',
          unique_key='order_date', on_schema_change='fail') }}

{% set as_of = var('as_of', run_started_at.strftime('%Y-%m-%d %H:%M:%S')) %}
{% set watermark = none %}
{% if is_incremental() and execute %}
  {% set watermark = run_query('select max(loaded_through) from ' ~ this).columns[0][0] %}
{% endif %}

with versions as (
    select *, row_number() over (partition by order_id order by _loaded_at desc) as rn
    from {{ source('raw', 'orders') }}
    where _loaded_at <= cast('{{ as_of }}' as timestamp)
),
{% if watermark %}
touched_days as (
    -- every day any version of a changed order has sat in: a moved order touches two days
    select distinct order_date
    from versions
    where order_id in (
        select order_id from versions
        where _loaded_at > cast('{{ watermark }}' as timestamp) - interval '{{ var("overlap_minutes", 60) }}' minute
    )
),
{% endif %}
current_orders as (
    select * from versions where rn = 1
)
select
    order_date,
    count(*) as orders,
    sum(amount) as revenue,
    max(_loaded_at) as loaded_through
from current_orders
{% if watermark %}
where order_date in (select order_date from touched_days)
{% endif %}
group by order_date
```

- The key is the period. delete+insert on `order_date` removes every stored day present in the new result and writes the recomputed one.
- Each touched day is recomputed from all of its rows, old and new. Filtering the source to new rows and then grouping would overwrite a full day with a partial sum.
- `loaded_through` carries the high-water mark, since an aggregate has no row-level load time.
- A day whose rows have all gone (every order moved or deleted) is in `touched_days` and absent from the result, so its stale row is not replaced. If that can happen, delete touched days in a pre-step, or emit a zero row for them.
- As written, `versions` reads the whole source to find the days. On a large source, read touched days from the recent load range first, pass them as literals or a date range, and scan only those partitions. The simpler form, when lateness is bounded: recompute the last K whole days, with K at least the measured maximum lateness, and replace those partitions. Build an aggregate on top of an incremental row-level model when you can, so only one model deals with versions.
- A distinct count or a percentile is recomputed per period the same way. It cannot be rolled up from daily rows into a month: build the month as its own recomputed period.

## Deletes

A filter on arriving rows never sees a row that was removed. Pick by what the source offers:

| The source gives | Handling |
|---|---|
| A soft-delete flag or a change feed with delete events | The delete arrives as a changed row. Carry the flag and filter it downstream, or delete on merge |
| Nothing, but the key set for a bounded range is cheap to read | Each run, compare keys in the target with keys in the source over that range and delete the missing ones. Bound the range, or one bad source read deletes everything: refuse to delete when the source returns far fewer keys than last time |
| Nothing, and the table is large | Deleted rows stay until the next full rebuild. State that lag to the consumers and count the leftovers in the drift check |

Whichever is chosen, a deleted row also changes every aggregate period it sat in.

## Schema changes

dbt's `on_schema_change` decides what an incremental run does when the model's columns differ from the table's:

| Setting | Does |
|---|---|
| `ignore` (default) | Runs on the old columns. A new column is silently absent from the table |
| `fail` | Stops the run. The safest default: a person decides |
| `append_new_columns` | Adds new columns. Removed columns stay |
| `sync_all_columns` | Adds new columns, drops removed ones, and applies type changes |

Two things none of them do. Existing rows get null in a new column, since nothing is backfilled. And a change to the logic of an existing column is not a schema change at all: new rows get the new logic, old rows keep the old, and the table now holds both.

So a column added or changed on an incremental model is one of:

- **Backfill by range.** Run the model for the full history in bounded slices (a model with an `as_of` or date-range variable makes this a loop), then diff as in step 4. Costs what the slices scan.
- **Full rebuild.** State its cost and duration from step 1, check source retention first, and schedule it when readers can tolerate the table being replaced.
- **Leave old rows as they are**, when the consumers only need the column going forward. Record the date from which it is valid in the column's description.

Say which, with the cost, and wait for approval before either of the first two.
