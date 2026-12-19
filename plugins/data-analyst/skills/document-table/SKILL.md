---
name: document-table
description: Record what is known about a table in the data context layer, so the next analyst or agent starts with it. Covers the grain and key, columns with their meaning and units, warnings and traps, joins that were measured (did the join multiply rows, on what date) and who uses the table. Every entry is measured or attributed to a named person, with the date. Use when someone asks to document a table or write a data dictionary entry, wants to save what an exploration or a wrong number just taught them about a table, asks to record that a join fans out or a column is unreliable, or asks what is already documented about a table and what is missing.
argument-hint: "<table name> [what to record]"
---

<!-- Draws on data-dictionary, semantic-model-builder and data-context-setup in
nimrodfisher/data-analytics-skills (https://github.com/nimrodfisher/data-analytics-skills,
MIT, (c) 2026 Nimrod Fisher) and on data-context-extractor in Anthropic's
knowledge-work-plugins (https://github.com/anthropics/knowledge-work-plugins/tree/main/data,
Apache-2.0). -->

# Document a Table

Write down what would stop the next person getting a wrong number from this table. The schema already says a column is called `amount` and holds a decimal. The entry says it is in cents, excludes tax, and is null for free orders.

Writing needs the data context layer. Its binding should have been provided to you ([systems.md](../../references/systems.md)); run `/setup-data-systems` if not. With the layer unbound, do steps 1 to 4, return the entry as a draft in the conversation, and say that nothing was recorded.

## 1. Read what is recorded

Find the table in the data context layer, then read warnings, read joins and see users. Describe the table in the warehouse when one is bound, for the current columns and types.

Compare the two. A documented column that no longer exists, or a column added since the entry was written, is itself a finding.

Done when you have the existing entry (or know there is none) and the current column list.

## 2. Collect claims, each with its evidence

A **claim** is one statement about the table. Each claim carries one of two kinds of evidence, and the date:

- **Measured**: a query or command you ran, or one in this conversation, with its result. "Key `(order_id, line_no)` is unique: 1,204,331 rows, 1,204,331 distinct, measured 2026-03-02, partitions 2025-01-01 onward."
- **Attributed**: a named person or a linked document said so. "`amount` is in cents, per Dana Ruiz (payments), 2026-03-02." A column comment or an old wiki page is attributed to that source, with its own date.

Sources, in the order to take them: the conversation so far (a profile from `explore-data`, a fan-out found by `review-sql`, a correction from the user), queries you can run now, and the person in front of you.

A claim with neither kind of evidence is a guess from a column name. Turn it into a measurement by running the check, or into a question for the owner. Leave it out of the entry until one of those answers it.

Done when every claim you intend to record has evidence and a date, and every guess is on the question list.

## 3. Fill the gaps that cause wrong numbers

Check that the entry will answer these. Where it cannot, measure it (estimate the query first, as the warehouse binding says) or ask.

- **Grain and key**: what one row is, the columns that identify it, and the counts that prove uniqueness. For a table that keeps history, also the column or filter that selects the current row.
- **Columns**: document only the columns a reader could misread. For each: the meaning in business words, the unit and currency, the time zone of a timestamp and the event it records, what null means, and the allowed values of a status with the ones that mean "real".
- **Warnings**: anything that makes a query run and return the wrong number. Rows to exclude (test accounts, soft deletes, internal users) with the filter that removes them. Definition or schema changes with the date ("before 2024-03-01 `status` used numeric codes"). Known duplicates. How late data arrives and which recent days are incomplete. Name the column a warning applies to, so it surfaces when a query reads that column.
- **Joins**: for each join, the other table, the key columns on both sides, the cardinality as measured (one to one, many to one, or multiplies rows, with the row counts before and after), the orphan rate, and the date. `explore-data` step 5 has the queries. A join nobody measured is recorded as "not measured", never as one to one.
- **Used by**: the project, dashboard or model, the columns it reads and what for.
- **A trusted number**: one published figure with its period and source that a new query can be reconciled against, when the owner can give one.

Done when each of the six has an entry, or a line saying it is unknown and who could answer.

## 4. Draft the entry

Write it the way the binding lays a table out. Where the binding leaves the layout open, use this:

```markdown
# <database>.<schema>.<table>

One row per <grain>. Key: (<columns>). <rows> rows, <distinct> distinct keys, measured <date>.
Owner: <person or team>. Refreshed <schedule>; data settles after <n> days.

## Columns
- `amount`: order value in cents, USD, excluding tax. Null for free orders. (Dana Ruiz, 2026-03-02)

## Warnings
- 2026-03-02 `status`: `'test'` rows are internal QA, 3.1% of rows. Filter `status <> 'test'`. (measured: queries/status_values.sql)

## Joins
- 2026-03-02 to `customers` on `customer_id`: many to one, 0.2% orphans, row count unchanged (1,204,331 before and after).
- 2026-03-02 to `shipments` on `order_id`: multiplies rows (1,204,331 to 1,391,870). Aggregate shipments to one row per order first.

## Used by
- weekly-revenue dashboard: `amount`, `created_at`, for net revenue by week.
```

Keep each line short enough to be read in a query-writing session. A long column list with nothing surprising in it buries the three warnings that matter.

When a new claim contradicts a recorded one, keep both in the draft with their dates and evidence, and ask the user which stands. A measurement outranks an older attribution, and the owner outranks both.

Done when every line of the draft shows its evidence and date, and no line restates the schema.

## 5. Confirm, then record

Show the user the draft and exactly what would change: lines added, lines replaced, and where. Writing to a shared catalog is a `needs-approval` action: wait for a yes. A Markdown file in the user's own repository is written once they have seen the draft.

Then, as the binding says: attach a note for each warning and each join, and record use for each user. Replace a superseded line and keep its date in the new one ("was many to one on 2025-06-10"). Read the entry back after writing to confirm it landed.

A warning that came from a number turning out wrong is also a lesson. When a knowledge base is bound, offer to add a lesson there and link it from the warning.

Done when the entry reads back as written, or the draft has been returned with a plain statement that nothing was recorded and why.
