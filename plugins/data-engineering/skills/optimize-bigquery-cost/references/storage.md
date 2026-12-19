# Storage

For when storage is a real share of the bill, or the user asks about physical against logical billing, retention, or time travel. Start from queries 7 and 8 in [where-the-money-goes.md](where-the-money-goes.md).

## How storage is billed

- **Logical billing** (the default) charges for uncompressed bytes. Time travel and fail-safe bytes are free.
- **Physical billing** charges for compressed bytes at a higher rate per GiB, and charges time travel and fail-safe bytes at the active rate.
- **Active and long-term.** A table, or a partition of a partitioned table, moves to the long-term rate after 90 days without modification. At list price that is about half the active rate. Any write to it starts the 90 days again.
- **Time travel** keeps changed and deleted data for 2 to 7 days, set per dataset with `max_time_travel_hours`. **Fail-safe** keeps it for a further 7 days and cannot be configured.
- The billing model is a dataset setting. It applies to every table in the dataset.

Rates differ by region and by contract. Take them from the user or from the [storage pricing page](https://cloud.google.com/bigquery/pricing#storage) for their location, and name the source in the answer.

## Physical or logical billing

Decide per dataset. Export the per-table bytes with the extract query in where-the-money-goes.md (query 7) to a CSV, then:

```bash
uv run "${CLAUDE_SKILL_DIR}/scripts/storage_billing.py" extract.csv \
  --active-logical-rate <rate> --long-term-logical-rate <rate> \
  --active-physical-rate <rate> --long-term-physical-rate <rate> \
  --time-travel-hours 168 48
```

It prints, per dataset, the monthly cost under each model, the difference, the compression ratio, the share of physical bytes that is time travel and fail-safe, and (with `--time-travel-hours CURRENT NEW`) the physical cost at a shorter window. `--json <path>` writes the same numbers. The four rates are required.

Read the result this way:

- **Physical is cheaper** when the data compresses by more than the ratio of the physical rate to the logical rate. Where physical costs twice as much per GiB, the break-even is 2 to 1 before overhead. Work the ratio out from the user's rates.
- **Time travel and fail-safe move the break-even.** A dataset with heavy churn (frequent `UPDATE` and `DELETE`, tables overwritten daily) carries a large share of such bytes, and physical billing charges for all of them. When that share is high, check the cost at a shorter time travel window before ruling physical out.
- **One snapshot is not enough for a dataset that churns.** Time travel and fail-safe bytes swing day to day. Take the extract on several days across a normal cycle, or read `TABLE_STORAGE_USAGE_TIMELINE`, before recommending a switch.
- **A deleted table is free under logical billing and keeps billing under physical** until time travel and fail-safe run out, 9 to 14 days. Deleting data that was on the long-term rate moves it to the active rate for that time, so a large delete under physical billing raises the bill before it lowers it.

The switch is the user's own step, in the dataset's details in the console. Give them the analysis and these three facts, and no command:

- After a change, the model cannot be changed again for 14 days.
- It takes up to 24 hours to take effect.
- If the user plans to shorten time travel as well, that goes first, so the overhead is already down when physical billing starts.

## Retention

Each of these is a `needs-approval` action. Show the statement, the saving and what is lost.

**Partition expiration** for tables that only need a rolling window (logs, staging, events):

```sql
ALTER TABLE `<project>.<dataset>.<table>` SET OPTIONS (partition_expiration_days = 400);
```

Saving: the bytes in partitions older than the window, at their current rate, from query 7 or `INFORMATION_SCHEMA.PARTITIONS`. What is lost: every partition older than the window is deleted as soon as the option is set, and can be recovered only within time travel and, through support, fail-safe. After that it is gone for good. State the number of partitions and the oldest date that will remain, and confirm who relies on older data. `default_partition_expiration_days` on a dataset applies to tables created afterwards.

**Table expiration** for scratch and temporary datasets: `default_table_expiration_days` on the dataset, or `expiration_timestamp` on a table. The whole table is deleted on that date.

**Tables nobody reads** (query 9) are a question for their owner. Cheaper than deleting and reversible: stop the pipeline that feeds one, or export it to Cloud Storage first. A drop is its own `needs-approval` action with the table named and the recovery window stated.

**Time travel window**, physical billing only:

```sql
ALTER SCHEMA `<project>.<dataset>` SET OPTIONS (max_time_travel_hours = 48);
```

Saving, approximately: time travel GiB × (1 − new hours ÷ current hours) × the active physical rate. Under logical billing the saving is zero, so do not propose it there. What is lost: the ability to query or restore the dataset's tables as they were more than the new window ago. Data older than the new window stays unrecoverable even if the window is raised again. The minimum is 48 hours.

**Copies.** A full copy of a table for development or backup bills as a second table. A table clone or a table snapshot bills only for the data that later differs from the base.

## Keep data on the long-term rate

An old table with a `long_term_share` near zero is being rewritten. Common causes, in order of how often they turn up:

- An unpartitioned table that gets any write at all. The whole table is one unit, so one appended row a day keeps all of it active. Partitioning lets the old partitions age.
- An `UPDATE` or `MERGE` with no filter on the partition column, which touches every partition. See the `MERGE` rewrite in [query-rewrites.md](query-rewrites.md).
- A scheduled `CREATE OR REPLACE TABLE` that rebuilds all history.
- Re-clustering by rewriting rows (see [partitioning-clustering.md](partitioning-clustering.md)).

The saving is the bytes that would age to long-term, times the difference between the two rates. It arrives 90 days after the rewriting stops, so say when.

## When the numbers do not match the invoice

- Daily storage charges are the monthly rate spread over the days of the month, so the same bytes cost more per day in February.
- A free allowance applies per billing account each month. Small projects can show less on the invoice than the bytes suggest.
- Clones and snapshots are overstated in `TABLE_STORAGE`.
- Tables whose files sit in the user's own Cloud Storage are billed there.
