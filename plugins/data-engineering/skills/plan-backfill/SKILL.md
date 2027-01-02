---
name: plan-backfill
description: "Plan a backfill or reprocessing of a date range so it is safe to run twice, right for the past dates, and complete downstream. Reads how the job writes and what it reads as of today, sets the smallest range from the data, lists what is built on that range, rehearses on one slice, and reconciles before against after. Use before anyone re-runs history: when someone says backfill this table, reprocess or re-run the last N days or months, rerun the pipeline after a bug fix, populate a new column for old rows, reload a source that arrived late or was corrected, restate numbers after a logic change, clear and re-run old Airflow runs, asks whether a full refresh is safe, or asks you to review a backfill script. Also use when a re-run has already left duplicates or changed numbers nobody expected. Not for a job that fails today, or for making a query cheaper."
argument-hint: "[table or job, and the date range]"
---

<!--
Ideas drawn on, in new words and a new structure. No passages are copied.
- github/awesome-copilot, skills/bigquery-pipeline-audit (MIT): set-based backfills with a chunk cap, write patterns that survive a re-run, time-consistent reads.
- astronomer/agents, skills/authoring-dags and skills/airflow (Apache-2.0): data-interval parameters in place of the wall clock, dry run before clearing runs.
- GoogleCloudPlatform/data-agent-kit-plugin, skills/accidental-data-loss-prevention (Apache-2.0): say the impact and wait before a destructive statement.
- dbt-labs/dbt-agent-skills (Apache-2.0) and the dbt documentation: incremental strategies, full refresh, microbatch.
-->

# Plan Backfill

A backfill runs today's code over past dates and writes over data people already use. It goes wrong in three quiet ways: the write adds to the old rows where it should replace them, the job reads today's inputs for past dates, or the table is fixed and everything built from it is not. All three finish green. Check them in that order, then rehearse on a slice before the real run.

## Ground rules

- **Planning only reads.** Steps 1 to 5 read code, lineage and metadata, and run aggregate `SELECT`s that are estimated first. Take the project, dataset and query budget from `docs/agents/warehouse.md` when it exists.
- **Every write waits for a yes**, including the scratch table and the before-copy. Show the statement or command in full, say what it replaces and how to undo it. Approval covers what was shown, once. A wider range is a new ask.
- **Published numbers belong to their owners.** You name them and ask. You do not restate them.
- Reply in plain words, verdict first: fine to run as is, fine with these changes, or not yet and why.

## 1. Say what is being fixed, and find the range from the data

Write one sentence: what is wrong, in which column or rows, and what right looks like. Then measure where the problem starts and stops. Aggregate the symptom per period (null rate, duplicate keys, target rows against source rows, the wrong value's share) across a window wider than the range the person gave. The range is where the symptom is non-zero, with at least one clean period on each side. A range taken from memory ("since the deploy") is usually off at one end.

Three things widen it:

- **The write key is not the event date.** Late rows land in a later load partition. Scope by the column the write replaces on.
- **Logic that looks across rows.** Rolling windows, sessions, dedup over a lookback and local-time days need input from outside the range. Pad what is read and keep what is written to the range.
- **State carried forward.** Running totals, first-seen flags, snapshot and type-2 tables carry every past row into every later one. A fix in the middle means rebuilding from the first bad period to today, or not at all.

For a new column, check that the source carried the field for the whole range. Where it starts later, the earlier rows stay null. Say from which date.

Done when the range has a start and an end on the write key, each backed by a query result, and you have said whether carried-forward state extends it.

## 2. Read how the job writes

Open the code that writes, not its description. Find the statement or the materialization config and answer: when this runs a second time over a range that already has rows, what happens to the old rows? Read [references/rerun-behaviour.md](references/rerun-behaviour.md) now for what each write pattern, dbt strategy and orchestrator re-run does.

- **Appends**: every re-run duplicates the range. Do not run it as is.
- **Merges or deletes on a key**: rows the fixed logic no longer produces stay. That matters whenever the fix removes rows (a filter, a dedup, a corrected join).
- **Replaces the range** (delete and insert in one transaction, partition overwrite, build beside and swap): safe to re-run, provided the range replaced equals the range rebuilt.

Check too that the job takes the range as a parameter. A dbt incremental model filtered on `max()` of its own table does nothing for past dates on a plain run, and `--full-refresh` rebuilds all history from whatever the source still holds. Count source rows per period over the range first. A source with shorter retention than the table turns a rebuild into a deletion.

A re-run through the orchestrator also repeats the task's side effects: partner files, emails, pushes to other systems. List them and say which will be switched off.

Done when you can state in one line what a second run does to existing rows, and the write replaces exactly the range.

## 3. Find the inputs read as of today

The past dates need the inputs they had then. Search the job and every model it selects for `current_date`, `now()`, `is_current`, `valid_to is null`, "latest" tables, `max(date)` subqueries, variables with a default of today, and joins to tables that are updated in place (statuses, prices, exchange rates, account owners, feature flags). For each, decide one of:

| The input | Then |
|---|---|
| Has history (validity dates, a dated table, a daily snapshot) | Join as of the row's date. Check how far back the history goes |
| Has no history, and today's value is what the fix intends | Keep it, and say the range is restated with today's values |
| Has no history, and today's value is wrong for the past | Leave those columns as they are, or stop and ask. Say what the rebuilt number would mean |

Today's logic is an input too. If a definition changed on purpose part-way through the range, rebuilding the older dates with the new definition rewrites history. Ask whether that is wanted. The join patterns and the checks are in [references/as-of-inputs.md](references/as-of-inputs.md). Read it when any input lands in the first row.

Done when every as-of-today input is listed with its decision, and each kept one has a sentence the reader of the numbers can understand.

## 4. List what is built from the range

Walk lineage down from the table: `dbt ls --select <model>+` and exposures, then what dbt does not see (scheduled queries, exports, reverse ETL, extracts, caches, feature tables). Put them in rebuild order. Two things to catch:

- **Incremental and aggregated children do not see changed history.** They need the same range re-run, each with its own answer to steps 2 and 3.
- **Frozen or published numbers**: closed finance periods, files sent to a partner, invoices, a training snapshot, a board deck. Name each, name its owner, and ask before the range reaches it. Splitting the backfill at the frozen boundary is often the answer.

Done when every consumer is marked rebuild, leave alone, or ask its owner, and the rebuilds are in order.

## 5. Size the run

Prefer one set-based statement over the range, or a few chunks (by month, say) with the count fixed in advance. A loop that issues a query per day is slow, costly and half-done when it fails. dbt microbatch does run a query per batch, so estimate one batch and multiply. Estimate the whole run before asking for approval and compare it with the budget.

Keep clear of the schedule. End the range before the period the scheduled run is writing, and pause the schedule or run between its runs. Two writers on one range give duplicates or a half-replaced table.

Done when the run has an estimate, a chunk plan, and a time that cannot overlap the scheduled run.

## 6. Rehearse on one slice

Pick one small period that shows the problem. Write down what should change before looking: which periods, which direction, roughly how much, and what should stay the same. Build the slice into a scratch table and compare it with the live rows using [references/compare.md](references/compare.md): row counts, key totals, keys only on one side, duplicates.

A change outside the prediction is a finding, not noise. An unexpected drop in rows usually means a missing source period. A change in a column the fix never touched usually means an as-of-today input.

Then take the before-state of the whole range (a copy, a clone or a snapshot, plus whole-table totals per period) and state the rollback statement. Warehouse time travel expires, so look up the retention and do not count on it past that.

Done when the slice matches the prediction or the differences are explained, and the before-copy and the rollback exist.

## 7. Run, reconcile, report

Run exactly what was approved, parent first, then the children in order. After each table: totals per period before against after, no duplicate keys, and periods outside the range identical to the saved totals. Then report: the range, what changed per period, what was rebuilt downstream, what was left alone and why, what is waiting on an owner, and where the before-copy is and when it will be dropped.

Done when every period in the range has a before and an after, every period outside it is shown unchanged, and nothing downstream is stale without being named.

## When the answer is short

**Go ahead.** The write replaces the range it rebuilds, the range is a parameter, the inputs are immutable or already joined as of the row's date, and nothing downstream is frozen. Say it is fine to run, and give only steps 6 and 7. Do not invent changes to a script that is already right.

**Don't.** The history needed no longer exists, the source for the range is gone, or the only consumers are frozen. Say what can be done: fix forward from a stated date, mark the affected range, or add a correction beside the old numbers.

## When asked to just rerun it

Three reads take minutes and decide it: the write statement (step 2), a search for as-of-today inputs (step 3), and whether anything published sits on the range (step 4). If all three are clean, say so and run the slice. If one is not, answer in two sentences with the evidence: "A rerun as it stands will double March, because the job appends (line 42). With the insert changed to replace the range it is safe, and I can show you one day first."
