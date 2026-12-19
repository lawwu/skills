# Inputs read as of today

A scheduled run reads its inputs minutes after the events happen, so "the current value" and "the value at the time" agree. A backfill breaks that. This file covers how to find such inputs, how to join them as of the row's date, and what to say when history does not exist.

## Where they hide

| Looks like | Why it is as of today |
|---|---|
| `current_date`, `now()`, `getdate()`, `datetime.now()`, `run_started_at` in a filter or a calculation | Ages, tenures, "days since" and "last 30 days" are computed from the day of the backfill |
| `where is_current`, `valid_to is null`, a `_latest` or `_current` view | Picks today's version of a customer, product, plan or owner |
| A join to a table with no date in the join | The table is updated in place: status, price, tier, territory, flag |
| `(select max(rate_date) from ...)` | The newest rate or price for every past row |
| A source row whose columns change after creation (`status`, `amount`, `updated_at`) | The order that was `paid` then is `refunded` now |
| A variable or macro whose default is today | The range parameter is honoured in one place and not another |
| A seed, a mapping file, a config table | Edited since, with no record of what it said then |

Check each candidate by asking whether the table keeps more than one row per key over time. If it does not, there is no history to join to.

## Joining as of the row's date

A dimension with validity dates. The interval is half-open and the open row has a null end:

```sql
select f.order_id, d.region
from f
join dim_customer d
  on d.customer_id = f.customer_id
 and f.order_ts >= d.valid_from
 and (f.order_ts < d.valid_to or d.valid_to is null)
```

Check the join before trusting it. Each fact row should match exactly one version:

```sql
select f.order_id, count(d.customer_id) as matches
from f
left join dim_customer d
  on d.customer_id = f.customer_id
 and f.order_ts >= d.valid_from
 and (f.order_ts < d.valid_to or d.valid_to is null)
group by 1
having count(d.customer_id) <> 1
```

Zero matches means the fact is older than the dimension's history. Two or more means overlapping versions, and the backfill would double those rows.

A dated lookup such as exchange rates, taking the latest rate on or before the row's date so that weekends and gaps still match:

```sql
select f.order_id, f.amount * r.usd_rate as amount_usd, r.rate_date
from f
join fx r
  on r.currency = f.currency
 and r.rate_date = (select max(r2.rate_date) from fx r2
                    where r2.currency = f.currency
                      and r2.rate_date <= cast(f.order_ts as date))
```

Where the warehouse has an `ASOF JOIN`, it is the cheaper form of the same thing.

Replace the wall clock with the run's own date: the data interval in Airflow, the partition key in Dagster, the batch bounds in dbt microbatch, or a `--vars` date in other dbt models. A calculation that is meant to be relative to the row ("age at order") uses the row's date and needs no parameter.

## How far back the history goes

History that starts after the range starts is the common surprise. Measure it:

```sql
select min(valid_from) as history_starts,
       count(*) filter (where valid_to is null) as open_rows
from dim_customer
```

A snapshot table started last quarter gives every earlier date the first version it captured, which is a guess presented as history. Split the range at `history_starts` and decide each side on its own.

Warehouse time travel reads a table as it was, for a short retention window set per table or dataset. It helps for a mistake made this week and not for last quarter. Look up the window before planning around it.

## When there is no history

Choose per input, and say it in the report in words the reader of the numbers would use.

- **Today's value is the point.** A corrected mapping or a fixed region code should apply to all dates. Say: "March is restated using the corrected region mapping."
- **Today's value is tolerable.** Say what moved and bound it: "Revenue in USD for January uses today's exchange rates. Against the rates at the time it would differ by up to the rate movement since, N% for EUR." Fill in N from the rates table. Measure the bound where you can.
- **Today's value is wrong for the past.** Rebuild only the columns the fix touches and carry the rest over from the existing rows, or leave the range alone and fix forward. An update of the one column is often a smaller and safer backfill than a rebuild of the row.

Then start capturing history from today (a snapshot, a dated table), so the next backfill has it. That is a suggestion to make, not a change to slip in.
