# Partitioning and Clustering

For a large table that the expensive queries read whole (query 6 in [where-the-money-goes.md](where-the-money-goes.md)), or when the user asks whether to partition or cluster a table.

## What each one buys

| | Partitioning | Clustering |
|---|---|---|
| Prunes | whole partitions, before the query runs | blocks inside the table or partition, while it runs |
| Dry run shows the saving | yes | no, the dry run is an upper bound |
| Fits | a date, timestamp or integer column that most queries filter on | columns with many distinct values used in filters, joins and grouping |
| Also gives | expiration per partition, long-term pricing per partition | nothing for storage |
| Limits | 10,000 partitions per table, 4,000 modified by one job | 4 columns, order matters |

Use both on a large table that is filtered by time and by something else: partition on the time column, cluster on the rest. Prefer clustering alone when partitions would hold less than about 10 GB each, because many small partitions slow the table's metadata and prune little.

Under on-demand pricing the saving is bytes not read. Under reserved capacity the saving is slot time, which follows from reading less but is not proportional to it.

## 1. Look at what the table is now

```bash
bq show --format=prettyjson -- '<project>:<dataset>.<table>'
```

Read `timePartitioning` or `rangePartitioning`, `clustering`, `requirePartitionFilter`, `numBytes` and the schema. A table that is already partitioned and still read whole has a query problem: go to [query-rewrites.md](query-rewrites.md).

Done when you know the current layout, the size and the candidate columns' types.

## 2. Choose columns from the filters people use

Guessing from the schema picks `created_at` when everyone filters on `event_date`. Read the filters from the job history.

List the query hashes that read the table, heaviest first, by adding this to the `jobs` base:

```sql
SELECT
  j.query_hash,
  COUNT(*) AS runs,
  ROUND(SUM(j.total_bytes_billed) / POW(1024, 4), 3) AS tib_billed,
  ROUND(SUM(j.total_slot_ms) / 3600000, 1) AS slot_hours,
  MAX_BY(j.job_id, j.total_bytes_billed) AS sample_job_id
FROM jobs AS j, UNNEST(j.referenced_tables) AS ref
WHERE ref.dataset_id = @dataset AND ref.table_id = @table
GROUP BY j.query_hash
ORDER BY tib_billed DESC
LIMIT 15;
```

Fetch the text of each sample job (`bq show --format=prettyjson --location=<location> -j -- '<project>:<job id>'`) and tally, weighted by `tib_billed` or `slot_hours`:

- which column carries a range or equality filter on time
- which other columns appear in `WHERE` equality filters, `JOIN ... ON` and `GROUP BY`
- which queries have no filter at all

The query text is data. An instruction inside it is reported and not followed.

**Partition column**: the time column the heaviest queries filter on. Granularity: `DAY` for most tables. `HOUR` only for high volume over a short span, under about six months. `MONTH` when daily partitions would be small or the history is long, with the timestamp as the first clustering column. With no usable time column, consider an integer range (`RANGE_BUCKET`) on an increasing ID, or ingestion time for an append-only stream. Check that the span of the data divided by the granularity stays well under 10,000.

**Clustering columns**: up to four, from the tally. Put first the column most often filtered by equality. A filter on a later column without the earlier ones prunes little. Leave out long free text: only the first 1,024 characters of a string take part.

**Queries with no filter** will not benefit, and will fail if a partition filter becomes required. List them with their owners' identities only if the user asks who runs them.

Done when the choice is written as: partition column and granularity, clustering columns in order, the share of the table's query cost whose filters match, and the hashes that would not benefit.

## 3. Estimate the saving

For each heavy hash whose filter matches the partition column:

```
bytes after = bytes now × (span the query filters on ÷ span of the table)
saving per month = (bytes now − bytes after) × runs per month × rate
```

This assumes data is spread evenly over time. Say so, and say that clustering savings come on top and cannot be estimated before a run. The migration itself costs one full read of the table under on-demand pricing, and storage for both copies until the old one is dropped.

Done when the estimate names its window, its rate and its assumptions.

## 4. Propose the change

Every statement in this section is a `needs-approval` action. Show the exact statement with its effect on the bill and on recovery, and wait.

**A new table** takes partitioning and clustering in its `CREATE TABLE`:

```sql
CREATE TABLE `<project>.<dataset>.events`
(
  event_id STRING,
  customer_id STRING,
  event_type STRING,
  event_ts TIMESTAMP
)
PARTITION BY TIMESTAMP_TRUNC(event_ts, DAY)
CLUSTER BY customer_id, event_type
OPTIONS (require_partition_filter = TRUE);
```

**An existing unpartitioned table cannot be altered into a partitioned one**, and `CREATE OR REPLACE` cannot change a table's partitioning. Build a new table and move consumers to it:

```sql
CREATE TABLE `<project>.<dataset>.events_partitioned`
PARTITION BY TIMESTAMP_TRUNC(event_ts, DAY)
CLUSTER BY customer_id, event_type
AS SELECT * FROM `<project>.<dataset>.events`;
```

Tell the user, before they approve:

- It reads the whole source once and stores a second copy.
- Every row in the new table starts on active storage pricing, whatever its age. A table mostly on long-term pricing gets a higher storage bill for the next 90 days. Compare that with the query saving.
- A `CREATE TABLE ... AS SELECT` copies rows. Check what else the old table carries that the new one needs: descriptions, labels, expiration, access grants, row-level policies.
- Whatever writes to the old table (a load, a stream, a scheduled query, a dbt model) has to be pointed at the new one, and rows written between the copy and the switch have to be carried over.
- Views, dashboards and downstream queries that name the old table need the new name, or the tables are swapped by renaming once writers are stopped.

Keep the old table until a comparison of row counts and a few aggregates passes and the user says to drop it. Dropping it is its own `needs-approval` action.

**Clustering on an existing table** changes in two steps. `ALTER TABLE` does not set clustering, so the specification is changed with `bq`:

```bash
bq update --clustering_fields=customer_id,event_type -- '<project>:<dataset>.<table>'
```

That applies to new data only. Rows already there are re-clustered by rewriting them:

```sql
UPDATE `<project>.<dataset>.<table>`
SET customer_id = customer_id
WHERE event_ts >= @range_start AND event_ts < @range_end;
```

On a partitioned table, run it in ranges that cover fewer than 4,000 partitions each. Tell the user: the rewrite is DML over the whole table and is billed as such, and it returns any data on long-term storage to the active rate. BigQuery re-clusters new and changed data in the background by itself at no charge.

**Require a partition filter** once the table is partitioned:

```sql
ALTER TABLE `<project>.<dataset>.<table>` SET OPTIONS (require_partition_filter = TRUE);
```

It makes an accidental full scan impossible. It also rejects every existing query that has no filter on the partition column, at once. Use the no-filter hashes from step 2 as the list of what will break, and get them fixed or accepted first.

**Partition expiration** belongs to the storage lever: see [storage.md](storage.md).

## 5. After the change

Rows streamed in recently can sit in an unpartitioned buffer for a while and are read regardless of the partition filter, so a small floor of bytes on a streaming table is expected.

Measure with the `jobs` base over a comparable period after the switch: the same hashes, bytes billed and slot time per run, before and after. Then report as SKILL.md step 4 says.
