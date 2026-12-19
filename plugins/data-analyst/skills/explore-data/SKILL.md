---
name: explore-data
description: Profile a table or file you have not worked with before, starting with what one row is and what identifies it, then nulls, distributions, time coverage and gaps, duplicates, suspicious values and join keys. Ends in a short profile and the questions to put to the data's owner. Use when someone hands over a new table, CSV or Parquet file and asks what is in it, asks what the grain or primary key of a table is, asks whether a dataset is complete or has gaps, wants to know if a table is safe to use for an analysis, or is about to join to a table nobody on the team has used.
argument-hint: "<table name or file path>"
---

<!-- Draws on programmatic-eda and data-quality-audit in nimrodfisher/data-analytics-skills
(https://github.com/nimrodfisher/data-analytics-skills, MIT, (c) 2026 Nimrod Fisher) and on
explore-data in Anthropic's knowledge-work-plugins
(https://github.com/anthropics/knowledge-work-plugins/tree/main/data, Apache-2.0).
scripts/profile.py is adapted in part from nimrodfisher's profiling scripts. -->

# Explore Data

First contact with a table or file. The output is a **profile**: what one row is, what the data covers, what is wrong with it, and what only its owner can answer. Every later query inherits the mistakes made here, so the **grain** comes first and nothing is aggregated until it is settled.

Data headed for model training goes to `check-dataset-quality` in the agentic-ml plugin after step 2: it owns label, leakage and split checks. This skill is for an analyst about to query the data.

## 1. Read what is already known

When a data context layer is bound ([systems.md](../../references/systems.md)), find the table there, then read warnings, read joins and see users. A recorded grain or warning is a claim with a date: carry it into step 2 and measure it again. With the layer unbound, carry on with what the user gave you.

For a warehouse table, describe the table for its columns, types, partitioning and row count. Estimate every profiling query before running it, as the warehouse binding says, and filter on the partition column. On a table too large to scan within the budget, profile the most recent complete partitions and say which ones.

Done when you can name the source, its size, and each recorded warning you will re-test.

## 2. Establish the grain and the key

The **grain** is what one row is ("one row per order line", "one row per account per day"). The **key** is the smallest set of columns that identifies a row. Establish both before reading any distribution, because every count and sum below depends on them.

For a file:

```bash
uv run "${CLAUDE_SKILL_DIR}/scripts/profile.py" <file.csv|file.parquet> [--key col1,col2] [--json profile.json]
```

It reports each column's type, null rate, distinct count, range and top values, the columns and pairs that are unique, exact duplicate rows, and date coverage with gaps. `--key` tests a key someone claimed.

For a warehouse table, test the key in the warehouse and pull back only the counts:

```sql
SELECT COUNT(*) AS row_count,
       COUNT(DISTINCT <key>) AS distinct_keys,        -- for a pair, group by both and count groups
       COUNT(*) - COUNT(<key>) AS null_keys
FROM <table> WHERE <partition filter>;
```

- A unique column or pair is a **candidate**. In a small sample a pair can be unique by accident (a date and a line number). Accept a key only when it also reads as an identity: say the grain in one sentence and check that the sentence names every key column.
- When the stated key has duplicates, pull five duplicated keys and compare the rows side by side. Rows that differ in a timestamp or version column mean the table keeps history and the real key includes that column. Identical rows mean a load ran twice.
- A key with nulls identifies nothing for those rows. Count them and ask what they are.
- A table that keeps history (snapshots, slowly changing dimensions, an event log of updates) has two grains: the entity and the entity at a point in time. Name both, and name the column or filter that selects the current row.

Done when you can write "one row per ..., identified by (...)", with the row count and distinct key count that prove it, or you have written the exact failure (how many keys repeat, and an example) as the first question for the owner.

## 3. Profile the columns

Read the profile column by column, looking for what would make a number wrong:

- **Nulls that mean something.** A null `cancelled_at` means not cancelled. A null `country` means unknown. Say which each is. A null rate that changes sharply over time marks the date a column was introduced or a pipeline changed: check null rate by month for any column over 5% null.
- **Missing values that are not null**: empty strings, `N/A`, `unknown`, `0` or `-1` in an id, `1970-01-01`, `9999-12-31`. They pass every `IS NOT NULL` filter.
- **Categories**: read the full value list of every column under 50 distinct values. Look for the same value spelled two ways, and for values that mark rows most analyses exclude (`test`, `internal`, `deleted`, `draft`).
- **Numbers**: the unit (cents or dollars, seconds or milliseconds) and the currency, read from the magnitudes and confirmed with the owner. Negative values where the meaning is a quantity, a spike at a round number or a cap, and a top percentile hundreds of times the median are each a question.
- **Ids**: whether numeric-looking ids are stored as strings, with leading zeros or mixed case, since that decides whether a join matches.
- **Flags and statuses**: whether a soft-delete or validity column exists (`deleted_at`, `is_active`, `valid_to`), and what share of rows it removes.

Done when every column is classed as key, dimension, measure, time or free text, and every flagged value has either an explanation you measured or a question for the owner.

## 4. Time coverage

- Name each date column and what event it records (created, completed, loaded, updated). Two date columns on one row are two different answers to "when".
- Find the time zone: stored in UTC or local, and whether the type carries a zone. Check where the daily low falls: a low at 08:00 in the stored hour points at UTC storage for a US business.
- Count rows per day (or the table's natural period) over the whole span. Look for missing periods, periods at a fraction of the usual volume, a step change that marks a migration, and rows dated in the future.
- Find the freshness and the lag: the newest row, and how many days back the daily count is still below its settled level. That lag is how late data arrives, and it sets which periods an analysis may treat as complete.

Done when you can state the first and last date, every gap, the time zone, and the last period that is complete.

## 5. Join keys

For each column that points at another table:

```sql
SELECT COUNT(*) AS left_rows,
       COUNT(r.<key>) AS matched,
       COUNT(*) - COUNT(r.<key>) AS orphans
FROM <table> l LEFT JOIN (SELECT DISTINCT <key> FROM <other>) r ON l.<fk> = r.<key>;

SELECT COUNT(*) AS rows_in_other, COUNT(DISTINCT <key>) AS distinct_keys FROM <other>;
```

The first gives the orphan rate. The second says whether joining multiplies rows: more rows than distinct keys in the other table means it does. Record the direction ("many orders to one customer") and the date you measured it. [traps.md](../review-sql/references/traps.md) has the full fan-out check when a join looks wrong.

Done when each join you expect to use has an orphan rate and a stated cardinality, or is listed as not measured.

## 6. Write the profile

Keep it to one screen and follow [reporting.md](../../references/reporting.md). In this order:

1. **Grain and key**, with the counts that prove them.
2. **Coverage**: rows, date span, time zone, gaps, last complete period, and what was scanned if less than everything.
3. **Traps**: each thing that would make a number wrong, with its size ("3.1% of rows have `status = 'test'`"), most damaging first, using the severity levels in reporting.md.
4. **Columns worth knowing**: only the ones with a unit, a surprising meaning or a caveat.
5. **Joins measured**: key, cardinality, orphan rate, date.
6. **Questions for the owner**: each one specific and answerable, with the evidence beside it ("412 `order_id` values appear twice with different `updated_at`. Is this table a history, and which row is current?"). Always ask which rows are normally excluded, which date column the team reports on, and for one trusted number to check a query against.
7. **Not checked**.

When a data context layer is bound, offer to record the profile there (grain, keys, warnings and measured joins; writing needs approval), so the next person starts from step 2 with the answers. A query built on this table goes through `write-sql`.
