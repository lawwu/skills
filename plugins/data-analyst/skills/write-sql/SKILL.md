---
name: write-sql
description: Turn a question into a SQL query that returns the right number. Reads the team's metric definition and the tables' recorded warnings and joins first, states what one row is at every step, writes in the bound warehouse's dialect (BigQuery, Snowflake, PostgreSQL, DuckDB), estimates before running, and structures the query so a reviewer can check it. Use when someone asks a question that needs a query written ("how many customers ordered twice last quarter"), asks for SQL for a metric or a report, wants a query translated from one dialect to another, or wants a tangled query rewritten so it can be read and trusted.
argument-hint: "<the question, or the query to rewrite>"
---

<!-- Draws on write-query and sql-queries in Anthropic's knowledge-work-plugins
(https://github.com/anthropics/knowledge-work-plugins/tree/main/data, Apache-2.0) and on
sql-review in nimrodfisher/data-analytics-skills
(https://github.com/nimrodfisher/data-analytics-skills, MIT, (c) 2026 Nimrod Fisher). -->

# Write SQL

Syntax is the easy part. The query is right when it counts the thing the person meant, over the population and period they meant, with every join leaving the row count where it should be. Most wrong numbers are decided before the first `SELECT` is typed, so the first three steps involve no SQL.

## 1. Pin the question

Restate the request as four things:

- **Metric**: what is counted or summed, and for a ratio, the numerator and the denominator.
- **Population**: who or what is in, and what is filtered out.
- **Period**: start, end, time zone, and which date column decides membership.
- **Result grain**: "one row per ..." of the output.

When a knowledge base is bound ([systems.md](../../references/systems.md)), read the standard for each metric named and use its definition as written, including its date column and exclusions. With no standard, or the knowledge base unbound, write your definition out as an assumption.

Ask one question when two readings give different numbers and nothing settles which is meant (order date or payment date, gross or net, all users or paying users). Otherwise state the reading you chose and carry on.

Done when all four are written down and each metric is marked "team standard" or "assumed".

## 2. Read the tables

When a data context layer is bound, find data for the question, then read warnings and read joins for every table you intend to use. A warning names rows to exclude or a column that changed meaning. A recorded join says whether it multiplied rows the last time someone measured. With the layer unbound, describe each table in the warehouse and treat every join as unmeasured.

Take the **dialect** from the warehouse binding. With the warehouse unbound, take it from the user's existing SQL or ask, and say which dialect you wrote.

For each table, know its grain and key before using it. A table whose grain nobody has recorded goes through `explore-data` step 2 first: a query on an unknown grain is a guess.

Done when each table has a grain, a key, its standard exclusions, and the date column and time zone you will filter on.

## 3. Plan the grain path

Before writing SQL, list the steps as one line each:

`<cte name>`: one row per `<grain>`, from `<source>`, to `<purpose>`.

- Start from the table whose grain is the thing being counted.
- Every join keeps the left grain: the right side has one row per join key. When it has more, add a step that aggregates it to one row per key, then join that.
- Two many-sided tables hanging off one parent (orders with items and with payments) are each aggregated to the parent's grain separately. Joined raw, they multiply each other.
- A table that keeps history is joined with a date condition, or reduced to one row per entity first.
- Carry numerators and denominators as separate columns to the last step and divide once there.

Done when the last line's grain equals the result grain from step 1, and no join in the plan has an unstated cardinality.

## 4. Write the query

One CTE per line of the plan, in the same order.

- **Name each CTE for what a row is**: `orders_per_customer`, `first_paid_invoice`, `daily_active_accounts`. A reviewer reading `base`, `tmp2` or `final` has to re-derive the grain.
- Open each CTE with a comment giving its grain: `-- one row per customer: completed orders in the period`.
- Put a table's standard exclusions and its partition filter in the first CTE that reads it, and select only the columns used.
- Write date ranges half-open (`>= start AND < end`), convert to the reporting time zone before truncating, and end the range at the last complete period.
- Give every window an `ORDER BY` that cannot tie, and an explicit frame where the default is not the one wanted.
- Make each choice about NULLs visible: `COALESCE` where NULL means zero, a comment where it means unknown.
- Guard division against a zero denominator and against integer truncation.

[dialects.md](references/dialects.md) has the forms that differ between BigQuery, Snowflake, PostgreSQL and DuckDB: date truncation and the first day of the week, time zones, integer division, `QUALIFY`, safe casts, arrays and JSON, approximate distinct counts, string case, and NULL ordering. Read it when writing for a dialect, and for every construct in it when translating a query: a translated query that runs is not yet a query that returns the same number.

[traps.md](../review-sql/references/traps.md) is the catalogue of ways a query runs and returns the wrong number. Read it when the query has a join, a window function, a ratio or a `UNION`.

Done when every CTE has a grain comment that matches the plan, and the query reads top to bottom as the plan does.

## 5. Estimate, run, and check the shape

With the warehouse bound:

1. Estimate the query as the binding says. Over the binding's budget, narrow it (a tighter partition filter, fewer columns, a sample of the period) or ask: running it is a `needs-approval` action.
2. Run it.
3. Check the grain of the result: grouping by the result grain and counting returns no group above one.
4. For every join whose cardinality was unmeasured, compare the row count and the sum of the main measure before and after it. Any change means step 3 was wrong: fix the plan, then the query.
5. Read the number against common sense: a rate between 0 and 1, a count below the population, the last period no lower than the others for lack of days.

With the warehouse unbound, return the query as a **draft**, say it has not been run, and list the checks in items 3 and 4 as queries for the user to run.

Done when the query ran and passed items 3 to 5, or it is labelled a draft with its checks attached.

## 6. Hand over

Give the query with, per [reporting.md](../../references/reporting.md), what its number carries: definition, population, period, grain and source. List the assumptions from step 1 and anything in the data context layer you relied on. For work larger than a lookup, save the query under `queries/` in the analysis folder, named for what it returns.

Then hand it to `review-sql`. The author of a query is the person least likely to see its fan-out, and a number is reported as unreviewed until that pass is done.

When a join you measured or an exclusion you discovered is missing from the data context layer, offer to record it there (writing needs approval).
