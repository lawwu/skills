---
name: review-sql
description: Review a SQL query for correctness, meaning queries that run and return the wrong number. Works through a catalogue of traps (join fan-out, wrong grain, NULL handling, date and time zone errors, partial periods, double counting, population errors), proves each finding with a check query, then looks at cost. Returns findings by severity and a corrected query. Use when someone asks to review or check a query, asks whether a number from a query can be trusted, says a query's result looks too high or too low, has a query that disagrees with a dashboard or another query, or asks why a query is slow or expensive.
argument-hint: "<query, or path to a .sql file>"
---

<!-- The trap catalogue draws on sql-review in nimrodfisher/data-analytics-skills
(https://github.com/nimrodfisher/data-analytics-skills, MIT, (c) 2026 Nimrod Fisher) and on
sql-queries and validate-data in Anthropic's knowledge-work-plugins
(https://github.com/anthropics/knowledge-work-plugins/tree/main/data, Apache-2.0). -->

# Review SQL

A query that errors gets fixed. A query that runs and returns a plausible wrong number gets shipped. This review hunts the second kind. A finding is **proved** when a check query was run and its result shows the fault, and **suspected** when it rests on reading alone.

[references/traps.md](references/traps.md) is the catalogue: each trap, the check that detects it, and the fix. Read it before step 3.

## 1. Pin down what the query should return

A query is only wrong against an intent. Establish, from the person who asked or the surrounding analysis:

- The question in one sentence, and the number or table that answers it.
- The **grain** of the result: "one row per ...".
- The definition of each metric. When a knowledge base is bound ([systems.md](../../references/systems.md)), read the standard for it. A query that computes *active users* differently from the team's standard is a `high` finding even when its arithmetic is sound.
- The population and the period, with the time zone.

With no stated intent, infer it from the query, write it down as an assumption at the top of the review, and review against that.

Done when the intent is one sentence plus a grain, and each metric has a definition or is marked "definition assumed".

## 2. Map the query

Read the query from the innermost step outward and write one line per CTE or subquery:

`<name>`: one row per `<grain>`. Reads `<tables>`. Filters `<conditions>`.

Then one line per join: left grain, right grain, key, and whether the right side has one row per key. That last part is a claim to test, not to assume. When a data context layer is bound, read warnings and read joins for every table in the query: a recorded fan-out or a standard exclusion the query lacks is a finding already.

Done when every step has a grain line and every join has a stated cardinality, each marked measured, recorded or assumed.

## 3. Walk the traps

Take every trap in [traps.md](references/traps.md) in order and decide for this query: **present**, **absent**, or **does not apply** (no join, no window function, no division). Deciding "absent" needs a reason tied to the query, such as the line that handles it or a check result.

For each trap that could be present, run its check:

- **Warehouse bound**: adapt the check from traps.md to the query's tables and CTEs, estimate it as the warehouse binding says, and run it. Checks only read. Keep each one cheap: the same partition filter as the query, counts and sums pulled back, never rows in bulk. A check over the binding's budget is a `needs-approval` action. Save the checks that found something beside the query.
- **Data to hand without a binding**: when the query reads files in the workspace, or the user gave a connection, run the checks there (`uv run --with duckdb python` reads CSV and Parquet in place). Data you can read is data you check.
- **No data to hand**: write the check query into the finding for the user to run, and mark the finding suspected. Reasoning that a join "should be" one to one proves nothing: the fan-out trap exists because someone reasoned that way.

Run the fan-out check on every join whose cardinality is assumed, whatever the query looks like. It is the most common wrong number and the cheapest to prove.

Done when every trap in the catalogue has a verdict for this query, and each "present" carries a check result or the word suspected.

## 4. Reconcile the result

When the query can be run, test its output against something independent:

- The headline total against a trusted source: a finance table, the dashboard of record, a figure recorded in the data context layer. State the gap as a percentage and explain any gap above the team's tolerance (1% when none is set).
- Parts against the whole: segment rows sum to the ungrouped total, unless the query is meant to overlap.
- Magnitude: a rate between 0 and 1, a count below the size of the population, a per-user average a person could plausibly reach.

A total that reconciles does not clear the traps. Two errors can cancel (a fan-out and a missing population), which is why step 3 comes first.

Done when the headline number matches an independent source within tolerance, the gap is explained, or the review says no trusted source was available.

## 5. Cost and performance

A lower-severity pass, made after correctness. Findings here are `low` unless the query would exceed the binding's budget, which is `medium`.

- A partitioned or clustered table read with no filter on that column, or with the column wrapped in a function so the filter cannot prune.
- `SELECT *` on a columnar warehouse, where each extra column is bytes billed.
- A join done before the aggregation or filter that would have shrunk its input.
- A correlated subquery in the `SELECT` list, or a self-join, that a window function replaces.
- `COUNT(DISTINCT)` on a huge column where an approximate count would answer the question. Say that the result becomes approximate.
- `ORDER BY` inside a CTE, and a `DISTINCT` or `UNION` doing a dedup nobody needs.
- The same large scan repeated in several CTEs.

Give the estimate before and after a suggested change when the warehouse is bound. A rewrite for speed is re-checked against the original: same rows, same totals.

Done when each item is marked found or clear, and no performance change alters the result.

## 6. Report

Follow [reporting.md](../../references/reporting.md) for severity levels and for what a number carries. When the person who asked wants a number and a yes or no, lead with those: the verdict, the right number, the one cause in a sentence. The findings table and the checks follow for whoever maintains the query, and a clean query gets a short reply.

1. **Verdict** in one line: the number can be trusted, can be trusted after the listed fixes, or is wrong.
2. **Intent reviewed against**, with assumptions.
3. **Findings**, most severe first:

   | # | Severity | Problem | Where | Evidence | Fix |
   |---|---|---|---|---|---|
   | 1 | `blocker` | Join fan-out | `orders` to `shipments`, line 14 | Proved: 1,204,331 rows before, 1,391,870 after; `SUM(amount)` up 15.6% | Aggregate `shipments` to one row per `order_id` first |

   The evidence cell says proved or suspected and gives the check's result. Put the check queries below the table.
4. **Corrected query**, complete and runnable, with a grain comment on each CTE and a comment at each change. When the warehouse is bound, run it and give the old and new headline numbers side by side.
5. **Not checked**: traps left suspected, tables you could not read, and whether a trusted total was available.

A correction that changes a number someone has already shared goes to them plainly: old value, new value, cause. A trap found in a table (a join that multiplies, an exclusion nobody wrote down) belongs in the data context layer: when one is bound, offer to record it there (writing to it needs approval). A query that feeds an analysis for a stakeholder goes on to `check-analysis`.
