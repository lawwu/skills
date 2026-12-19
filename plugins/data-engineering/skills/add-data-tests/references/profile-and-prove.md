# Profile, write, prove

Read this at step 2 for the profiling queries, at step 4 for syntax, and at step 5 for the way to break a test on purpose. The examples use one model, `fct_orders` (one row per order, built by joining `raw_orders` to `raw_items` and summing item amounts), and were run on dbt Core 1.12 with DuckDB. Adjust date and `replace` syntax for your warehouse.

## Profiling queries

Run these with `dbt show --inline "<sql>"` or the warehouse client. On a large table, add a filter on the partition column and say which period you profiled.

Grain. The three numbers are equal when the key holds, and `null_keys` is 0:

```sql
select count(*) as n_rows,
       count(distinct order_id) as distinct_keys,
       count(*) - count(order_id) as null_keys
from fct_orders
```

Composite grain. Group by the parts, never by a concatenation, which is null when any part is null:

```sql
select order_id, line, count(*) as n
from raw_items
group by order_id, line
having count(*) > 1
limit 20
```

Values of a categorical column, with null as its own row and the dates each value was seen. A value last seen two years ago and a value first seen yesterday mean different things:

```sql
select status, count(*) as n, min(ordered_at) as first_seen, max(ordered_at) as last_seen
from fct_orders
group by status
order by n desc
```

Nulls over time. A steady rate is usually how the data is; a rate that starts on one date is usually a bug or a source change:

```sql
select date_trunc('month', ordered_at) as month,
       count(*) as n_rows,
       count(*) - count(customer_id) as customer_id_nulls
from fct_orders
group by 1
order by 1
```

Orphans. Report null child keys and orphans separately, since the relationship test ignores the first:

```sql
select count(*) as child_rows,
       count(*) - count(c.customer_id) as null_child_keys,
       count(c.customer_id) - count(p.customer_id) as orphans
from fct_orders c
left join (select distinct customer_id from raw_customers) p
  on c.customer_id = p.customer_id
```

Rows and totals across the transformation:

```sql
select (select count(*) from raw_orders) as rows_in,
       (select count(*) from fct_orders) as rows_out,
       (select sum(amount) from raw_items) as total_in,
       (select sum(amount) from fct_orders) as total_out
```

## dbt syntax

Match the project. `data_tests:` is the key from dbt 1.8 (`tests:` before it). Nesting test arguments under `arguments:` is the form from dbt 1.10.5; older projects put them directly under the test name. Mixing forms in one project draws deprecation warnings, so copy a neighbouring file.

```yaml
models:
  - name: fct_orders
    columns:
      - name: order_id
        data_tests: [unique, not_null]
      - name: customer_id
        data_tests:
          - relationships:
              arguments:
                to: ref('raw_customers')
                field: customer_id
              config:
                severity: warn
                where: "ordered_at >= current_date - interval '7 days'"
      - name: status
        data_tests:
          - accepted_values:
              arguments:
                values: ['paid', 'refunded']
              description: "A status the revenue logic has no branch for. Look at the newest rows in raw_orders first."
              config:
                severity: error
                warn_if: ">0"
                error_if: ">10"
```

`warn_if` and `error_if` compare against the number of failing rows. For a known backlog, set the threshold at the measured count and write that count and its date in the description.

A reconciliation is a singular test: a file in `tests/` whose query returns the rows that are wrong. It needs no package. Use a full outer join so a key missing from either side fails, and a tolerance sized to the rounding of the type, not to make it pass:

```sql
-- tests/fct_orders_amount_reconciles.sql
-- Order totals in fct_orders equal the item lines they were built from, per order.
with model as (
    select order_id, amount from {{ ref('fct_orders') }}
),
source as (
    select order_id, sum(amount) as amount from {{ ref('raw_items') }} group by 1
)
select
    coalesce(m.order_id, s.order_id) as order_id,
    m.amount as model_amount,
    s.amount as source_amount
from model m
full outer join source s on m.order_id = s.order_id
where m.order_id is null
   or s.order_id is null
   or abs(m.amount - s.amount) > 0.005
```

Row count in equals row count out:

```sql
-- tests/fct_orders_rowcount_matches_orders.sql
select n_model, n_source
from (
    select
        (select count(*) from {{ ref('fct_orders') }}) as n_model,
        (select count(*) from {{ ref('raw_orders') }}) as n_source
) counts
where n_model <> n_source
```

A composite grain as a singular test, with a threshold set in the file:

```sql
-- tests/raw_items_grain.sql
{{ config(severity = 'warn', warn_if = '>2', error_if = '>50') }}
select order_id, line, count(*) as n
from {{ ref('raw_items') }}
group by order_id, line
having count(*) > 1
```

When `dbt_utils` is already installed, `unique_combination_of_columns`, `equal_rowcount` and `expression_is_true` do the same jobs in YAML.

Freshness at an entry point (not run here; from dbt 1.10 `freshness` and `loaded_at_field` sit under `config:` on the source or table, check the project's version). `dbt source freshness` evaluates it:

```yaml
sources:
  - name: shop
    config:
      loaded_at_field: _loaded_at
      freshness:
        warn_after: {count: 12, period: hour}
        error_after: {count: 24, period: hour}
    tables:
      - name: orders
```

A unit test, for logic the data may not exercise. Inputs list only the columns the case needs:

```yaml
unit_tests:
  - name: fct_orders_sums_item_lines
    model: fct_orders
    given:
      - input: ref('raw_orders')
        rows:
          - {order_id: 1, customer_id: 10, status: paid, ordered_at: 2026-12-01}
      - input: ref('raw_items')
        rows:
          - {order_id: 1, line: 1, amount: 12.00}
          - {order_id: 1, line: 2, amount: 8.00}
    expect:
      rows:
        - {order_id: 1, amount: 20.00}
```

Outside dbt the same tests exist under other names: a Great Expectations expectation or a Soda check per tier, or a scheduled query that raises when it returns rows. The steps do not change.

## Break it on purpose

`dbt test` (or `dbt compile`) writes each test's SQL to `target/compiled/<project>/`. Take that SQL, replace the model's relation name with a subquery that carries the breakage, and run it as a `SELECT`. Nothing is written. A test has caught the breakage when it returns at least one row.

| Breakage | Replace the relation with | Should fail |
|---|---|---|
| Duplicate key | `(select * from R union all select * from R where order_id = <a real key>)` | grain |
| Orphan | `(select * replace (<a key absent from the parent> as customer_id) from R)` | relationship |
| New category | `(select * replace ('chargeback' as status) from R)` | accepted values |
| Wrong total | `(select * replace (amount + 1 as amount) from R)` | reconciliation |
| Missing row | `(select * from R where order_id <> <a real key>)` | reconciliation, row count |

`select * replace` exists in DuckDB, BigQuery and Snowflake (as `select * replace (expr as col)`); elsewhere list the columns. Pick a real key from inside the test's `where` window, or the mutation lands on rows the test never reads.

On the example model the five mutations gave this, which is the pattern to expect: each breakage is caught by the tests written for it and passes the rest.

| Test | Today | Duplicate | Orphan | New category | Wrong total | Missing row |
|---|---|---|---|---|---|---|
| unique order_id | 0 | 1 | 0 | 0 | 0 | 0 |
| relationships customer_id | 0 | 0 | 4 | 0 | 0 | 0 |
| accepted_values status | 0 | 0 | 0 | 1 | 0 | 0 |
| amount reconciles | 0 | 0 | 0 | 0 | 5 | 1 |
| row count matches | 0 | 1 | 0 | 0 | 0 | 1 |

Two things this run shows. The reconciliation did not notice the duplicated order, because the duplicate carried the same amount as its source: only the grain test catches it. And the relationship test, run here with a `where` on the last few days, flagged 4 of the 5 orphaned rows: the fifth sits outside the window, where no breakage is seen.

Also check each test reads rows at all:

```sql
select count(*) as rows_tested from fct_orders where ordered_at >= current_date - interval '7 days'
```

Zero here means the test passes whatever the data looks like. Widen the window or fix the filter.

In a dev target you own, the other way is to build the model there, insert the bad row and run `dbt test`. That writes data, so say so and get a yes first.
