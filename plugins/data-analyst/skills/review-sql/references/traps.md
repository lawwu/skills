# Wrong-Number Traps

Each trap is a query that runs, returns a plausible number, and is wrong. Each entry gives the **check**: a query whose result proves the trap is present or absent. Replace `<...>` with names from the query under review. Wrap the query's own CTEs around a check to test an intermediate step: keep the `WITH` clause and swap the final `SELECT`.

Syntax here is plain SQL. Where a dialect differs, [dialects.md](../../write-sql/references/dialects.md) has the form to use.

## Contents

| Area | Traps |
|---|---|
| [Joins and grain](#joins-and-grain) | Join fan-out · Wrong grain · DISTINCT hiding a fan-out · Filter on the right side of a LEFT JOIN · Join that drops rows · History table joined without a date |
| [Dates and time](#dates-and-time) | Wrong date column · Time zone · Partial last period · Timestamp upper bound · Late-arriving data |
| [NULLs](#nulls) | NULL in NOT IN · NULL in a comparison · NULL in averages and sums |
| [Arithmetic and aggregation](#arithmetic-and-aggregation) | Integer division · COUNT against COUNT DISTINCT · Average of averages · Double counting after UNION · Window frame defaults |
| [Population](#population) | Survivorship · Soft deletes and test accounts |

---

## Joins and grain

### Join fan-out

A join to a table with several rows per key repeats the left row. Every `SUM` and `COUNT` of a left-side column is then multiplied. Two such joins from one table (orders to items and orders to payments) multiply each other.

```sql
-- Run once on the left input alone and once after each join. The three numbers must not change.
SELECT COUNT(*) AS row_count,
       COUNT(DISTINCT <left_key>) AS keys,
       SUM(<left_measure>) AS total
FROM <step>;

-- Which side repeats: any row returned means the join multiplies.
SELECT <join_key>, COUNT(*) AS n FROM <right_table> GROUP BY <join_key> HAVING COUNT(*) > 1 LIMIT 5;
```

Present when `row_count` or `total` grows across a join while `keys` stays the same. Fix: aggregate the many side to one row per join key in its own CTE, then join.

### Wrong grain

The result has a different row identity from the one the question needs: one row per user per day where the reader assumes one per user, or a `GROUP BY` that includes a column which splits the group (a status that changes, a plan name with two spellings).

```sql
-- Returns no rows when the result is at the stated grain.
SELECT <stated_grain_columns>, COUNT(*) AS n
FROM <result> GROUP BY <stated_grain_columns> HAVING COUNT(*) > 1 LIMIT 5;
```

Present when any row comes back. Also read each `GROUP BY` against the sentence "one row per ...": a grouped column absent from that sentence splits the grain. Fix: remove or aggregate the extra column, or state the finer grain and aggregate again above it.

### DISTINCT hiding a fan-out

`SELECT DISTINCT` or `COUNT(DISTINCT id)` placed after a join makes row counts look right while sums on the same rows stay multiplied. It also deletes legitimate repeats (two orders of the same amount on the same day).

```sql
-- Remove the DISTINCT and compare.
SELECT COUNT(*) AS row_count, COUNT(DISTINCT <grain_key>) AS keys FROM <step_without_distinct>;
```

Present when `row_count` exceeds `keys`: the `DISTINCT` is covering a fan-out. Fix the join as in *Join fan-out*, then delete the `DISTINCT`. A `DISTINCT` kept in the query has a comment saying which duplicates it removes and why they exist.

### Filter on the right side of a LEFT JOIN

`LEFT JOIN b ... WHERE b.col = 'x'` removes every left row with no match, because the unmatched row has `b.col` NULL. The query becomes an inner join, and "customers with no orders" vanish from a count of customers.

```sql
-- Left rows before the join against left keys surviving the WHERE.
SELECT (SELECT COUNT(DISTINCT <left_key>) FROM <left_table> WHERE <left_filters>) AS expected,
       (SELECT COUNT(DISTINCT <left_key>) FROM <query_body>) AS kept;
```

Present when `kept` is below `expected` and the question was about all left rows. Fix: move the condition into `ON`, or filter the right table in a CTE before the join. A `WHERE b.key IS NULL` anti-join is the one deliberate use.

### Join that drops rows

An inner join to a dimension drops facts whose key is missing, late or mistyped (`'00123'` against `123`, trailing spaces, mixed case). The total shrinks with no error.

```sql
SELECT COUNT(*) AS unmatched_rows, SUM(<measure>) AS unmatched_total
FROM <fact> f LEFT JOIN <dim> d ON f.<key> = d.<key>
WHERE d.<key> IS NULL;
```

Present when `unmatched_rows` is above zero. Report the share of the measure that was dropped. Fix: `LEFT JOIN` with an explicit `'unknown'` bucket, and cast or normalise both keys to one type.

### History table joined without a date

A slowly changing dimension or a daily snapshot holds several rows per entity. Joined on the entity key alone it fans out. Joined to "the current row" it restates history: last year's revenue lands in the segment the customer is in today.

```sql
-- More than one row per entity means the table keeps history.
SELECT COUNT(*) AS row_count, COUNT(DISTINCT <entity_key>) AS entities FROM <dim>;

-- Validity ranges must not overlap: returns no rows when they are clean.
SELECT a.<entity_key> FROM <dim> a JOIN <dim> b
  ON a.<entity_key> = b.<entity_key> AND a.<valid_from> < b.<valid_from> AND a.<valid_to> > b.<valid_from>
LIMIT 5;
```

Present when the table keeps history and the join has no date condition. Fix: join on the key and on the event date falling in the validity range (`f.event_at >= d.valid_from AND f.event_at < d.valid_to`), or on the snapshot date. Decide with the person who asked whether they want the attribute as it was then or as it is now, and say which in the answer.

---

## Dates and time

### Wrong date column

`created_at`, `completed_at`, `updated_at` and a partition date each answer a different question. Revenue by order date and revenue by payment date differ at every month end. `updated_at` moves a row to a new period every time it is touched.

```sql
-- How far the candidate columns disagree, at the reporting period.
SELECT COUNT(*) AS row_count,
       SUM(CASE WHEN CAST(<col_a> AS DATE) <> CAST(<col_b> AS DATE) THEN 1 ELSE 0 END) AS different_day,
       SUM(CASE WHEN <period_of_col_a> <> <period_of_col_b> THEN 1 ELSE 0 END) AS different_period
FROM <table> WHERE <filters>;
```

Present when the column used differs from the one the metric definition names, and `different_period` is not zero. Fix: use the column in the definition. With no definition, ask, and state the column in the answer.

### Time zone

Timestamps stored in UTC and grouped by day give UTC days. A business that reports in local time sees evening activity on the next day, and daily and month-end totals shift.

```sql
SELECT CAST(<ts> AS DATE) AS utc_day, CAST(<ts converted to the reporting zone> AS DATE) AS local_day, COUNT(*) AS n
FROM <table> WHERE <one recent week>
GROUP BY 1, 2 HAVING CAST(<ts> AS DATE) <> CAST(<ts converted to the reporting zone> AS DATE);
```

Present when rows come back and the query never converts. Also check each side of a comparison between a timestamp and a date literal: the literal is midnight in the session's zone. Fix: convert to the reporting zone before truncating, and name the zone in the answer.

### Partial last period

The current day, week or month is still filling. Compared with a full period it always looks like a drop.

```sql
SELECT <period>, COUNT(*) AS row_count, MIN(<ts>) AS first_seen, MAX(<ts>) AS last_seen,
       COUNT(DISTINCT CAST(<ts> AS DATE)) AS days_present
FROM <table> WHERE <last three periods> GROUP BY 1 ORDER BY 1;
```

Present when the last period has fewer `days_present` than the others, or `last_seen` stops short of the period's end. Fix: end the range at the last complete period, or compare the same number of elapsed days in each period and label it so.

### Timestamp upper bound

`BETWEEN '2026-03-01' AND '2026-03-31'` on a timestamp stops at midnight at the start of the 31st and loses that day. On a date column the same expression is right, which is why the bug survives review.

```sql
SELECT COUNT(*) AS rows_lost FROM <table>
WHERE <ts> > <end_literal> AND <ts> < <day after end_literal>;
```

Present when `rows_lost` is above zero. Fix: a half-open range, `>= start AND < day after end`.

### Late-arriving data

Recent days keep gaining rows for hours or days after the event (mobile events synced later, refunds, backfills). Yesterday is always low, and a number read twice changes.

```sql
-- Needs a load or ingestion timestamp. Lag from event to arrival, by event day.
SELECT CAST(<event_ts> AS DATE) AS event_day, COUNT(*) AS row_count,
       SUM(CASE WHEN <loaded_ts> > <event_ts plus one day> THEN 1 ELSE 0 END) AS arrived_late
FROM <table> WHERE <last 30 days> GROUP BY 1 ORDER BY 1;
```

Present when `arrived_late` is a material share on settled days: recent days will grow by about that share. With no load timestamp, run the daily count today and compare it with a saved earlier run, or read the lag from the data context layer. Fix: end the range before the settling window, and state the as-of time of the number.

---

## NULLs

### NULL in NOT IN

`x NOT IN (subquery)` returns no rows at all when the subquery yields a single NULL, since `x <> NULL` is unknown for every row.

```sql
SELECT COUNT(*) AS nulls_in_list FROM (<subquery>) s WHERE s.<col> IS NULL;
```

Present when `nulls_in_list` is above zero. Fix: `NOT EXISTS`, or filter NULLs out of the subquery.

### NULL in a comparison

`WHERE status <> 'cancelled'` drops rows where `status` is NULL. So does `NOT (a = b)`, and a `CASE WHEN x > 0 ... ELSE` sends NULLs to the `ELSE` branch silently. A join on a nullable key never matches NULL to NULL.

```sql
SELECT COUNT(*) AS null_rows, SUM(<measure>) AS null_total
FROM <table> WHERE <other filters> AND <col> IS NULL;
```

Present when `null_rows` is above zero and the query does not say which side NULLs belong on. Fix: decide, then write it (`<col> IS NULL OR <col> <> 'cancelled'`, or the dialect's NULL-safe comparison).

### NULL in averages and sums

`AVG(x)` divides by the non-null count. If NULL means zero (no purchases), the average is too high. `a + b` is NULL when either is NULL, so `SUM(a + b)` is smaller than `SUM(a) + SUM(b)`. `COUNT(x)` counts non-null rows and `COUNT(*)` counts all.

```sql
SELECT COUNT(*) AS row_count, COUNT(<x>) AS non_null,
       AVG(<x>) AS avg_ignoring_nulls, SUM(<x>) * 1.0 / COUNT(*) AS avg_nulls_as_zero
FROM <table> WHERE <filters>;
```

Present when the two averages differ and the query does not state which is meant. Fix: `COALESCE` where NULL means zero, leave it where NULL means unknown, and say which in the definition.

---

## Arithmetic and aggregation

### Integer division

In PostgreSQL and some other dialects `COUNT(a) / COUNT(b)` on integers truncates: a 37% rate becomes 0. See [dialects.md](../../write-sql/references/dialects.md) for which dialects truncate.

```sql
SELECT <numerator>, <denominator>, <numerator> / <denominator> AS as_written,
       <numerator> * 1.0 / <denominator> AS as_decimal
FROM <step>;
```

Present when `as_written` and `as_decimal` differ. Fix: multiply by `1.0` or cast one side, and guard a zero denominator with `NULLIF(<denominator>, 0)`.

### COUNT against COUNT DISTINCT

"How many customers ordered" needs `COUNT(DISTINCT customer_id)`. `COUNT(*)` counts orders. The reverse also bites: distinct counts do not add up across groups, so distinct users per day summed over a month counts a returning user up to 31 times.

```sql
SELECT COUNT(*) AS row_count, COUNT(<id>) AS non_null_ids, COUNT(DISTINCT <id>) AS distinct_ids FROM <step>;

-- For a total built from grouped distinct counts:
SELECT (SELECT SUM(<distinct_count>) FROM <grouped_result>) AS sum_of_groups,
       (SELECT COUNT(DISTINCT <id>) FROM <ungrouped_step>) AS true_total;
```

Present when the counted thing does not match the noun in the question, or `sum_of_groups` exceeds `true_total`. Fix: count the entity the question names, and compute a total from the ungrouped rows.

### Average of averages

`AVG` over per-group rates weights a group of 3 the same as a group of 30,000. The same holds for averaging daily averages, summing percentages, and averaging medians or percentiles.

```sql
SELECT AVG(<group_rate>) AS average_of_rates,
       SUM(<group_numerator>) * 1.0 / SUM(<group_denominator>) AS ratio_of_sums
FROM <grouped_result>;
```

Present when the two differ and the reader will take the number as the overall rate. Fix: carry numerators and denominators up and divide once at the top. Recompute a median or percentile from the row-level data.

### Double counting after UNION

`UNION ALL` of sources that overlap (web orders and all orders, a current table and an archive sharing a boundary day) counts the overlap twice. Plain `UNION` has the opposite fault: it removes legitimate identical rows and hides the overlap.

```sql
SELECT <key>, COUNT(*) AS n, COUNT(DISTINCT <source_label>) AS sources
FROM <unioned_step> GROUP BY <key> HAVING COUNT(*) > 1 LIMIT 5;
```

Present when a key appears in more than one source. Add a literal source label to each branch to run this. Fix: make the branches disjoint with an explicit boundary, use `UNION ALL`, and assert the key is unique afterwards.

### Window frame defaults

With `ORDER BY` and no frame, a window runs from the start of the partition to the current row and all its peers. So `LAST_VALUE` returns the current row, and a running `SUM` over tied `ORDER BY` values jumps by the whole tie at once. `ROW_NUMBER` over ties picks an arbitrary row, so "latest record per user" changes between runs.

```sql
-- Ties in the window's ordering: returns no rows when the order is total.
SELECT <partition_columns>, <order_columns>, COUNT(*) AS n
FROM <step> GROUP BY <partition_columns>, <order_columns> HAVING COUNT(*) > 1 LIMIT 5;
```

Present when ties exist, or `LAST_VALUE` / `NTH_VALUE` has no explicit frame. Fix: add a tiebreaker column that makes the order total, and write the frame out (`ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, or `... AND UNBOUNDED FOLLOWING` for `LAST_VALUE`).

---

## Population

### Survivorship

The table or filter holds only what exists now: active customers, live products, accounts not deleted. Historical rates computed on it leave out everyone who left, so retention, tenure and average order value all read high.

```sql
-- Does the population as of the start of the period match the one in the query?
SELECT (SELECT COUNT(*) FROM <entity_table> WHERE <created before period start>) AS existed_then,
       (SELECT COUNT(*) FROM <entity_table> WHERE <created before period start> AND <query's "current" filter>) AS in_query;
```

Present when `in_query` is below `existed_then`, or the entity table physically deletes rows (compare its count with distinct entities in an event table). Fix: define the population as of the start of the period, from a history table or from events, and state who is excluded.

### Soft deletes and test accounts

Deleted rows flagged with `deleted_at` or `is_active`, internal and test accounts, bots, sandbox orders and retried events all sit in the table and pass a query that does not name them.

```sql
SELECT <flag_column>, COUNT(*) AS row_count, SUM(<measure>) AS total
FROM <table> WHERE <filters> GROUP BY 1 ORDER BY 2 DESC;

-- Retried or replayed events: returns no rows when the event id is unique.
SELECT <event_id>, COUNT(*) AS n FROM <table> GROUP BY 1 HAVING COUNT(*) > 1 LIMIT 5;
```

Present when a flag value that should be excluded carries rows, or event ids repeat. Read warnings in the data context layer for the table's standard exclusions. Fix: apply the standard filter in the first CTE that reads the table, and list the exclusions with the number.
