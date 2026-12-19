---
name: build-incremental-model
description: "Decide whether a table or dbt model should be incremental, and build one that stays equal to a full rebuild. Measures rebuild cost, how late the source's rows arrive and whether they change after loading, then picks the filter, the key and the write strategy from those measurements and proves the result by diffing it against a full rebuild. Use when someone asks to make a model or table incremental, says a full refresh takes too long or costs too much, asks which incremental strategy, unique key or lookback window to use, reports an incremental model with missing rows, duplicates or totals that drift from a full refresh, says an incremental run is as slow as a full one, asks how to handle late-arriving data, updates or deletes in an incremental load, or needs to add or change a column on an incremental table. Not for one-off backfills of a table that is already correct."
argument-hint: "[model or table]"
---

<!--
Informed by three sources. Their ideas were weighed and the text, structure and examples here are new; nothing is copied.
- AltimateAI/data-engineering-skills, developing-incremental-models (MIT): https://github.com/AltimateAI/data-engineering-skills
- dbt-labs/dbt-agent-skills, adding-dbt-unit-test, special cases for incremental models (Apache-2.0): https://github.com/dbt-labs/dbt-agent-skills
- github/awesome-copilot, bigquery-pipeline-audit (MIT): https://github.com/github/awesome-copilot
-->

# Build Incremental Model

An incremental model trades a slow rebuild for a permanent risk: from the first run on, the table is the sum of every past run and can differ from what the SQL would produce today. The work is to decide whether that trade is worth it, and if so to build the model so that the difference is zero and stays measured.

The test of a correct incremental model is one sentence: after any number of runs, it holds the same rows a full rebuild of the same source would hold.

## Ground rules

- **Investigation only reads.** Steps 1 and 2 are `SELECT`s. Estimate each one first and ask before any that exceeds the query budget. Take project, dataset, the estimate and run commands and the budget from `docs/agents/warehouse.md` when it exists.
- **Every write waits for a yes.** Building the model, a scratch copy, a full refresh, a merge or a delete is shown in full with what it costs and what it replaces. A full refresh of a production table is the largest of these: see step 5 before proposing one.
- **Build and prove in a development schema.** The production table changes last, after the diff in step 4 is clean.
- **With nothing run, say so.** Give the query and the reason you could not run it. Do not describe a lag or a key as measured when it was assumed.

## 1. Decide whether it should be incremental

Get three numbers: rows in the table, how long a full rebuild takes, and what it costs. Run history has them (dbt's `target/run_results.json`, the orchestrator's task durations, the warehouse's job history). Add the schedule: how often it runs and how much slack there is before the next run or the first reader.

Keep it a full table when the rebuild fits the schedule and the budget with room for a year of growth. A rebuild of seconds or a few minutes is in this group whatever the row count. Say so, give the numbers, and stop. Row count alone decides nothing: a wide 5 million row table with heavy joins can deserve incremental and a narrow 200 million row one can rebuild in a minute.

Before choosing incremental for a slow model, check what makes it slow. A missing partition filter on the source, a join that fans out or a view stacked on views is fixed at the cause, and the model stays a full table.

Some logic cannot be made incremental by adding a filter, because each output row depends on rows outside any recent window: a running total, a rank or first-touch over a user's whole history, a distinct count over a span wider than the unit you would recompute, sessionization across a batch boundary. Name the dependency and offer the redesign (recompute the whole entity or period that changed, or keep a small state table). Do not ship a filter that silently changes the answer.

Done when you have told the user "stay full" with the numbers, or stated what incremental is expected to save per run and what it will cost to keep correct.

## 2. Measure the source

Read [references/measure-and-prove.md](references/measure-and-prove.md) for the queries. Take four measurements, on the real source, over at least a few weeks:

1. **Lateness.** The distribution of load time minus event time, and its maximum. The lookback window comes from this, not from a habit such as "3 days". Look at the tail: one mobile client that syncs after 9 days sets the window, or sets the share of rows you knowingly leave to the periodic rebuild.
2. **Mutability.** Are rows changed after first load? Which column records the change, and does every writer maintain it? A manual `UPDATE` or a backfill script often leaves `updated_at` untouched.
3. **Deletes.** Does the source hard-delete rows? Ask, and check the loader's settings. A filter on new rows cannot see a row that is gone.
4. **The key.** Count rows, distinct keys and null keys in the source. The candidate key has to be unique and never null. Duplicates make a merge fail on some warehouses and pick a row arbitrarily on others. A null key never matches, so the row is inserted again on every run.

Also list every other input of the model. A joined dimension that changes later leaves old fact rows holding the old attribute, and a full rebuild would give them the new one. Either join at read time, or widen the set of rows to reprocess to those whose dimension row changed.

Done when lateness has a measured maximum and distribution, mutability and deletes each have an answer with its evidence, the key check returned zero duplicates and zero nulls, and each joined input is marked static or changing.

## 3. Choose the filter, the key and the write

Read [references/patterns.md](references/patterns.md) for the worked dbt models, the strategy for each source shape, deletes and schema changes.

**Filter on when a row arrived, not on when its event happened.** Select source rows by load or ingestion timestamp greater than the target's high-water mark, minus a small overlap. A late event has an old event time and a new load time, so this catches it. The common pattern `event_ts > (select max(event_ts) from target)` drops every late row for good, and nothing fails.

**Keep the filter prunable.** A subquery in the filter can stop the warehouse from pruning partitions, and then the incremental run scans what the full one did. Fetch the high-water mark in its own statement and pass it as a literal, or use a fixed window. A fixed window counted back from now leaves a hole after any outage longer than the window, so a model that uses one needs a way to run for a stated range. Confirm pruning from the query plan or the bytes estimate, not from the SQL.

**With only an event timestamp,** use a fixed window at least as long as the measured maximum lateness, in whole partitions, and state what share of rows arrives later than that.

**The key holds business columns only.** Run ids, batch ids and load timestamps stay out of it: with one of them in the key, every rerun is a new row. A rerun and an overlapping window both replay rows, so plain append is safe only when nothing is ever replayed. Default to merge or delete+insert on the key, with the batch deduplicated to the latest version per key first.

**An aggregate recomputes whole periods.** Find every period touched by new, late or changed rows, recompute each from all of its source rows, and replace it. Adding the new rows' sums to stored totals double counts on rerun and cannot subtract an update. A row that moved from one period to another touches both.

**Deletes and silent updates need their own path**: a soft-delete flag from change data capture, a key reconciliation over a bounded range, or the periodic full rebuild as the stated remedy with its lag. Pick one and say which.

Done when the filter column, the overlap or window with the measurement behind it, the key, the write strategy and the delete path are each stated in a line, and the user has seen the model in full.

## 4. Prove it equals a full rebuild

A passing run and a plausible row count prove nothing here. In a development schema:

1. Build the model from the source as it stood at an earlier point, then run it incrementally over at least two later batches. The second batch has to contain what the design claims to handle: a late row, a changed row, a deleted row if the source deletes, a row that changes period for an aggregate.
2. Run the last batch a second time. The table must not change.
3. Keep a copy of the result, rebuild the model in full from the same source state, and diff the two: row counts, rows only on each side, duplicate keys.

The diff has to be empty in both directions. Any row on either side is a bug to explain before going on, not noise. The replay recipe, the diff query and the columns to leave out of it are in [references/measure-and-prove.md](references/measure-and-prove.md).

Done when the diff is empty after two batches and a rerun, and you have shown the user the counts. If the source cannot be replayed and no fixture was built, say the model is unproven.

## 5. Keep it equal

- **A drift check on a schedule.** Compare the incremental table with a recomputation from source over a bounded slice (the last closed month, a sample of keys) and alert on any difference. This is what turns "we rebuild weekly in case" into a number.
- **A periodic full rebuild, if the source still holds the history.** Check retention first. When the source keeps 90 days and the target holds three years, a full refresh deletes the difference. Protect such a model (`full_refresh: false` in dbt) and say why in its description.
- **Schema changes.** Set `on_schema_change` deliberately. No setting backfills a new column for existing rows, and no setting notices changed logic in an existing column. Both need a backfill or a full rebuild, with its cost stated. Details are in [references/patterns.md](references/patterns.md).

Done when the drift check and the rebuild policy are written down with an owner and a schedule, or the user has declined them knowing what goes unchecked.

## An existing model that is wrong, drifting or slow

Start at step 4: with approval, rebuild in full into a scratch table and diff. What the difference is made of names the cause.

| The diff shows | Usual cause | Look at |
|---|---|---|
| Rows only in the full rebuild | Late rows cut off by an event-time filter or a window shorter than the lateness | Step 2 lateness, the filter |
| Same keys, different values | Updates the filter never saw, a changed dimension, logic changed without a rebuild | Mutability, joined inputs, model history |
| Rows only in the incremental table | Hard deletes in the source, or source history that has expired | Deletes, retention |
| Duplicate keys | Key not unique, null keys, a run id in the key, append with replays | The key check |
| No difference, but the run is slow | Filter not pruning the source, or a merge scanning the whole target | The query plan, bytes scanned against a full run |

Fix the cause, prove the fix by step 4, then repair the table. A full refresh alone repairs today's table and leaves the cause in place.

## When the user pushes for the short way

- "Just add `is_incremental()` with `max(updated_at)`." Run the lateness query first. If rows arrive late, say how many per day would be dropped, and offer the load-time filter, which costs the same to write.
- "Just full refresh it." Check source retention and the rebuild cost first, then say whether it is safe and that the drift will return unless the cause is fixed.
- "Skip the diff, the counts look right." Counts match when a late row is missing and a duplicate is present. Offer the smallest proof: one replayed batch on a sample of dates.
- "It's small but make it incremental anyway." Give the rebuild time and what incremental would add to maintain. If they still want it, build it properly.

When the measurements say the plan is sound (immutable source, lateness inside the window, unique key, clean diff), say it is fine and go ahead. Do not manufacture a concern.

## The reply

Lead with the decision in plain words: stay full, go incremental with this filter and key, or what is wrong with the existing model. Give the numbers that decided it, with the period they were measured over. Then the model or change in full, awaiting approval, and what remains unchecked. Describe a check by what it showed, not by its step name here.
