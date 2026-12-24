# Query Rewrites

For a query hash near the top of the ranked list, or a query the user pasted. A rewrite changes no infrastructure, so it is the cheapest lever to try and the easiest to measure.

## Which number to move

- **On-demand**: bytes billed. Only reading less data lowers the bill. A faster join that reads the same columns costs the same.
- **Reserved capacity**: slot time. Reading less helps, and so does doing less work on what is read.

Say which one the rewrite targets before proposing it.

## Measure a rewrite

Dry-run the original and the rewrite, each from a file, with literal values in place of variables:

```bash
bq query --use_legacy_sql=false --location=<location> --dry_run < rewrite.sql
```

The saving per run is the difference in bytes. The saving per month is that difference times the runs per month from the ranked list, times the rate.

What a dry run does not tell you:

- **Clustering.** Block pruning happens while the query runs, so the dry run is an upper bound on a clustered table. The bytes billed of a real run is the measurement.
- **Row-level security and external tables** report zero bytes or none. That is a missing estimate.
- **Scripts.** A dry run stops at `IF`, `FOR` and `WHILE`, does not support `CREATE TEMP TABLE`, and cannot evaluate a variable inside a partition filter. Dry-run the main `SELECT` or `MERGE` alone, with literals for the variables and the original table for a temporary one.
- **Slot time.** There is no estimate before the run. Compare `total_slot_ms` across real runs of the old and new text, several of each, because slot time varies run to run.
- **DML.** Dry-running a `MERGE` or `UPDATE` needs write permission on the target table.

A rewrite must return the same rows. Where it does not (approximate functions, a narrower `MERGE`), say what changes and get a yes before it replaces the original.

## Read less data

**Name the columns.** BigQuery stores columns separately and bills for the ones read. Replace a top-level `SELECT *` with the columns the consumer uses. `SELECT *` inside a subquery or `EXISTS` is pruned by the planner and needs no change. `LIMIT` does not reduce the bytes billed for a scan. To look at rows, use the warehouse binding's "sample rows" operation (`bq head`), which is free.

**Filter on the partition column, against a constant.** For each partitioned table the query reads (`bq show --format=prettyjson` gives `timePartitioning` or `rangePartitioning`), check three things:

1. There is a filter on the partition column for every reference to the table, including each side of a self-join.
2. The filter compares against a constant, a parameter or a script variable. A scalar subquery such as `WHERE order_date = (SELECT MAX(order_date) FROM orders)` is resolved too late to prune. Read the value into a variable first:

   ```sql
   DECLARE max_order_date DATE DEFAULT (SELECT MAX(order_date) FROM `my_dataset.orders`);
   SELECT order_status, order_date FROM `my_dataset.orders` WHERE order_date = max_order_date;
   ```

   The `DECLARE` still reads the partition column of the whole table once. Bound it with its own filter when the table requires a partition filter.
3. The partition column stands alone on its side of the comparison. `DATE(ts)`, `CAST(ts AS DATE)`, `EXTRACT(DATE FROM ts)`, `DATE_TRUNC` and `TIMESTAMP_TRUNC` with constant arguments still prune. Arithmetic on the column or a formatting function does not:

   ```sql
   -- reads every partition
   WHERE order_ts + INTERVAL 1 DAY > CURRENT_TIMESTAMP()
   -- prunes
   WHERE order_ts > CURRENT_TIMESTAMP() - INTERVAL 1 DAY
   ```

**Filter a clustered table on its leading clustering columns.** A filter on the second clustering column without the first prunes little.

**Prune the target of a `MERGE`.** `ON T.id = S.id AND T.order_date = S.order_date` compares the partition column to another table's value, so every partition of the target is read, even for an empty source. Read the source's range into variables and add it to `ON` as a constant range:

```sql
DECLARE row_count INT64;
DECLARE min_date, max_date DATE;
SET (row_count, min_date, max_date) = (
  SELECT AS STRUCT COUNT(*), MIN(order_date), MAX(order_date) FROM `my_dataset.orders_staging`
);
IF row_count > 0 THEN
  MERGE `my_dataset.orders` AS T
  USING `my_dataset.orders_staging` AS S
  ON T.order_id = S.order_id
    AND T.order_date = S.order_date
    AND T.order_date BETWEEN min_date AND max_date
  WHEN MATCHED THEN UPDATE SET status = S.status
  WHEN NOT MATCHED THEN INSERT (order_id, order_date, status)
    VALUES (S.order_id, S.order_date, S.status);
END IF;
```

This is safe only when the partition column is part of the match key. When it is not (partitioned on `updated_at`, matched on `order_id`), a matching row can sit in any partition, and the range filter turns real matches into inserts and creates duplicates. Ask how far back a match can be and use that window, or leave the `MERGE` unpruned and say so. A `WHEN NOT MATCHED BY SOURCE` clause acts on every target row the source lacks: put the window in that clause's own condition and keep it out of `ON`, where it would mark every row outside the window as unmatched. A source whose dates are spread out (a few late rows) gives a wide range and little saving: dry-run before claiming it.

A pruned `MERGE` also protects the storage bill: DML that touches every partition restarts the 90-day clock to long-term pricing on all of them.

## Read it less often

These act on the "many runs" lines of the ranked list.

**Stop the repeated scan.** The same hash thousands of times a day is a schedule, a dashboard on auto-refresh or a loop in an application. Ask what consumes it and how fresh the result has to be. Options, cheapest first: lower the frequency, let the result cache answer (an identical query over unchanged tables is served from cache at no charge, and a non-deterministic function such as `CURRENT_TIMESTAMP()` in the text defeats it), or write the result to a small table once and point the consumers at that.

**Make a full refresh incremental.** A scheduled `CREATE OR REPLACE TABLE ... AS SELECT` over all history pays for all history every run. Process only the partitions that changed and merge or overwrite those. In dbt this is an incremental model with a partition filter on the source. State the late-arriving-data window the incremental logic assumes, because rows that arrive later than that are missed.

**Pre-aggregate with a materialized view.** When many queries repeat the same aggregation over a large table, a materialized view stores the result and keeps it current, and BigQuery can rewrite matching queries to read it without changing their text. It suits aggregations whose queries group and filter on a stable set of columns.

- The rewrite happens only when the view has the same base tables as the query, every column the query reads, and every row it reads. Define the view on the grouping columns people filter by, without a narrow filter of its own.
- It is not used for rewriting when the view references a logical view, uses `UNION ALL` or `LEFT OUTER JOIN`, is non-incremental, or reads a table with change data capture. Those views must be queried by name.
- Partition the view on the base table's partition column at the same granularity. Cluster on the output columns queries filter by.
- The view costs storage and refresh compute. Its saving is the bytes or slot time of the queries it absorbs, less that.
- Creating one is a `needs-approval` action. Afterwards, check a real run: `materialized_view_statistics` in `INFORMATION_SCHEMA.JOBS` shows `chosen = TRUE`, or a `rejected_reason`. A view that does not appear there at all does not match the query's shape.

## Do less work on what is read

These lower slot time. They matter on reserved capacity and change nothing on an on-demand bill.

- **Approximate distinct counts.** `APPROX_COUNT_DISTINCT(x)` in place of `COUNT(DISTINCT x)` on a large aggregation. The answer becomes an estimate, so propose it and let the person who reads the number decide.
- **Aggregate before joining.** Group a detail table by the join key before joining it to its parent, when the outer query groups by that key anyway.
- **Materialize a common table expression that is referenced several times** into a temporary table. Each reference is evaluated again otherwise.
- **`ORDER BY` only with `LIMIT`**, and never inside a `CREATE TABLE ... AS SELECT`, where the order is discarded.
- **Compare a date column to a date literal**, and use `BETWEEN` on the column in place of `EXTRACT` on it.
- **`LIKE` in place of `REGEXP_CONTAINS`** where the pattern is a plain substring or prefix.

For a query that is slow or failing, as opposed to costly, the work is diagnosis of the job's execution plan, which this skill does not cover.
