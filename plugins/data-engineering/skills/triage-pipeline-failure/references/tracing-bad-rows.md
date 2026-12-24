# Tracing bad rows

Read this when the first failure is a data test or a row count that is far off. The aim is three facts: how big it is, since when, and the first place the bad rows appear.

The examples use a failing `unique` test on `orders.order_id`, with a load timestamp `loaded_at`. Swap in the failing test's own condition for other tests. Every query is a `SELECT`: estimate it first, and filter to recent partitions on a large table.

## 1. Run the test's own query

Start from what the test checks, not from a guess. In dbt:

```
dbt compile --select <test_name>      # prints the SQL the test runs
dbt show --inline "<that SQL>" --limit 20
```

The test's failure count is the number of rows its query returns. For `unique` that is the number of duplicated keys, not the number of surplus rows. Report both.

## 2. Size it and date it

```sql
select count(*)                      as bad_keys,
       sum(n) - count(*)             as surplus_rows,
       min(first_seen)               as since,
       (select count(*) from orders) as total_rows
from (
  select order_id, count(*) as n, min(loaded_at) as first_seen
  from orders
  group by order_id
  having count(*) > 1
) d;
```

Then by load day, which shows whether it began with one load or has been there all along:

```sql
select cast(loaded_at as date)             as load_day,
       count(*)                            as row_count,
       count(distinct order_id)            as distinct_keys,
       count(*) - count(distinct order_id) as surplus_rows
from orders
group by 1
order by 1;
```

Read the dates against the run history. Bad rows that predate the first red run mean the test is new, was set to warn, or did not run, and the failure is older than it looks. The same table, by day, is the check for a count that dropped or doubled: compare each day with the same weekday before it.

## 3. Tell copies from conflicts

```sql
select count(*)                             as bad_keys,
       count(*) filter (where versions = 1) as exact_copies,
       count(*) filter (where versions > 1) as conflicting
from (
  select order_id, count(distinct (customer_id, amount, status)) as versions
  from orders
  group by order_id
  having count(*) > 1
) d;
```

List the business columns and leave out load metadata. The row-value `count(distinct (...))` and `filter` run on DuckDB and Postgres. On BigQuery use `count(distinct to_json_string(struct(...)))` and `countif`. On Snowflake use `count(distinct hash(...))` and `count_if`.

- **Exact copies** point at the load: a file delivered twice, a rerun of an append step, an overlapping extract window.
- **Conflicting rows** point at meaning: the source sends several versions of a record and the model keeps them all, or a join multiplies rows. Which version is right is the owner's call, which is why a `DISTINCT` or "keep the latest" in the failing model is not a fix until someone has said so.

## 4. Find where they enter

Run the same check on each parent of the failing model, oldest first, and on each table it joins to, on that table's own key:

```sql
select 'raw_orders' as relation, count(*) as row_count, count(distinct order_id) as distinct_keys from raw_orders
union all
select 'customers', count(*), count(distinct customer_id) from customers
union all
select 'orders', count(*), count(distinct order_id) from orders;
```

`dbt ls --select +<model> --resource-type model source` lists the parents.

- Rows and keys differ in a **source**: the bad rows arrive from outside. The fix is in the extract or with the source's owner, and the staging model needs a stated rule for duplicates.
- Every parent is unique on its key, and the model is not: a **join** in the model fans out. Find the joined table whose join column is not unique (`customers` above) and fix that table or the join condition.
- The model has more rows than its parent for the same window, and the parent is clean: the model **appended twice**. Compare counts for the window. This is a rerun, see [rerun-safety.md](rerun-safety.md).

The first relation where the check fails is where the fix goes. Models downstream of it inherit the rows and need a rebuild after the fix, not a patch of their own.

## 5. Other tests

| Failing check | Size and date it with | Usual entry points |
|---|---|---|
| `not_null` | Count of nulls by load day | A source field became optional, a left join stopped matching, a cast returned null |
| `accepted_values` | Count per new value, first seen date | The source added a value. Ask the owner what it means before adding it to the test or mapping it |
| `relationships` | Count of orphan keys by load day | The parent table loaded late or failed. A timing problem between two jobs looks like bad data |
| Freshness or row count | Max load time and row count per day against the same weekday | The upstream job is late, ran empty, or delivered a partial file |

For `relationships` and freshness, check the upstream job's run history before the data. When the parent was simply late, the child is correct once rerun after it, and the fix is ordering the two jobs.
