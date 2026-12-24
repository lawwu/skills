# Comparing before with after

The same four queries serve the rehearsal (scratch slice against live rows) and the reconciliation (before-copy against the rebuilt table). Swap the table names. The examples use `analytics.daily_revenue`, keyed on `order_date, customer_id`, for 5 to 9 March 2026. Estimate each query first. They are aggregates, so they are cheap next to the backfill itself.

## Before any write: totals for the whole table

Save one row per period for the whole table, not only the range. This is what proves afterwards that nothing outside the range moved. It creates a table, so it is part of the approved before-state.

```sql
create table scratch.daily_revenue_totals_before as
select order_date as period, count(*) as row_count, sum(revenue) as revenue
from analytics.daily_revenue
group by 1;
```

Use the two or three measures people read from the table. Add a count of distinct keys when the key is not the grain of the period.

## 1. Per period

```sql
with b as (
  select order_date as period, count(*) as row_count, sum(revenue) as revenue
  from scratch.daily_revenue_before group by 1
),
a as (
  select order_date as period, count(*) as row_count, sum(revenue) as revenue
  from scratch.daily_revenue_rehearsal group by 1
)
select coalesce(b.period, a.period) as period,
       b.row_count as rows_before, a.row_count as rows_after,
       b.revenue as revenue_before, a.revenue as revenue_after,
       coalesce(a.revenue, 0) - coalesce(b.revenue, 0) as revenue_change
from b
full outer join a on a.period = b.period
order by 1;
```

Read it against the prediction written before the rehearsal. A period present before and missing after means the source no longer has it.

## 2. By key

```sql
select case when b.order_date is null then 'only after'
            when a.order_date is null then 'only before'
            when a.orders <> b.orders or a.revenue <> b.revenue then 'changed'
            else 'same' end as status,
       count(*) as keys,
       sum(coalesce(a.revenue, 0) - coalesce(b.revenue, 0)) as revenue_change
from scratch.daily_revenue_before b
full outer join scratch.daily_revenue_rehearsal a
  on a.order_date = b.order_date and a.customer_id = b.customer_id
group by 1
order by 1;
```

List every non-key column in the `changed` test, and use the dialect's null-safe comparison for columns that can be null. Then count the changes per column. A fix to one column should change that column and the ones computed from it. A change anywhere else points at an input read as of today. Pull five example keys from each unexpected group and trace them to the source.

`only before` rows are the ones a merge on the key would have left behind.

## 3. Duplicates

```sql
select order_date, customer_id, count(*) as copies
from analytics.daily_revenue
where order_date >= date '2026-03-05' and order_date < date '2026-03-10'
group by 1, 2
having count(*) > 1;
```

No rows is the pass. Run it on the edges of the range as well, one period either side, where a delete filter and a select filter that disagree leave their mark.

## 4. Outside the range

```sql
with a as (
  select order_date as period, count(*) as row_count, sum(revenue) as revenue
  from analytics.daily_revenue group by 1
)
select coalesce(b.period, a.period) as period,
       b.row_count as rows_before, a.row_count as rows_after,
       b.revenue as revenue_before, a.revenue as revenue_after
from scratch.daily_revenue_totals_before b
full outer join a on a.period = b.period
where b.row_count is distinct from a.row_count
   or b.revenue is distinct from a.revenue
order by 1;
```

Every row returned should be a period inside the range. A period outside it is either the scheduled run doing its normal work (the newest periods) or damage. Tell them apart before going on.

## Reading the result

- **Size.** Compare the total change with what the bug should account for. A fix for test orders that removes 2% of revenue is plausible. One that removes 20% has found a second cause or made one.
- **Direction.** Every period should move the predicted way. One period moving the other way is worth a look on its own.
- **Nothing changed.** If the rehearsal equals the live rows, the job did not use the range, the fix is not in the code that ran, or the scope is wrong. It is not a pass.
- **Children.** After each downstream rebuild, run query 1 on the child and check that its change equals the parent's change at the child's grain.

In the report, give the per-period table for the range and one line for everything outside it, with the saved queries' location.
