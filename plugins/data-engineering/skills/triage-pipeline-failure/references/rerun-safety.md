# Rerun safety

Read this when the failed step appends, writes outside the warehouse, failed part way through a write, or when you cannot tell how it writes.

## How the step writes

Find the write in the code or the compiled SQL. Do not infer it from the step's name.

| The step | A rerun | Check first |
|---|---|---|
| Replaces the whole table (`create or replace`, dbt `table`, `view`) | Repeats cleanly | Nothing. The table is replaced in one statement |
| Overwrites a partition (`insert overwrite`, delete then insert for one date) | Repeats cleanly for that partition | The delete and the insert are in one transaction or one statement. If they are two, a failure between them leaves the partition empty |
| Merges on a key (dbt incremental with `unique_key`) | Repeats cleanly when the key is unique in the source | The key is unique in the new rows. Duplicate keys in the new rows make the merge error where the key already exists in the target, and get inserted twice where it does not |
| Appends (`insert into`, dbt incremental with no `unique_key`, a loader that writes files into a folder) | Adds a second copy of whatever the first attempt wrote | Whether the first attempt committed anything, and how the step picks its rows |
| Snapshots changes (dbt `snapshot`, change-data capture) | Safe to repeat, but records the source as it is now | Versions the source went through while the job was down are gone. Say that history has a gap and from when to when |
| Acts outside the warehouse (email, webhook, reverse ETL, file export, payment or ticket API) | Does it again | Whether the receiver deduplicates on an id. If not, the rerun skips this step or the owner decides |

An append step can still be safe: when it selects only rows newer than what the target already holds, a rerun after a committed attempt selects nothing. Read the filter. `where loaded_at > (select max(loaded_at) from target)` protects. `where load_date = '<run date>'` does not.

## What the failed attempt left

- **Did it commit?** Compare the target's row count for the run's window against the source, and against the same window the day before. Zero rows means nothing landed. A full count means the write finished and something after it failed. Anything between is a partial write.
- **Partial writes** happen when a step writes in batches, runs several statements outside a transaction, or writes files one by one. One dbt model is one statement on most warehouses, so within dbt the partial state is between models: some built, some not.
- **Temporary objects.** A leftover `__dbt_tmp` or staging table from the first attempt can make the retry fail with "already exists". That error is a symptom. Dropping the leftover is a write and waits for a yes.
- **State kept elsewhere.** A bookmark, a watermark table or a scheduler variable that advanced before the failure makes the rerun skip the rows that never landed. Check that it still points before the failed window.

## Which window the rerun reads

A scheduled run and a rerun the next morning are the same run only when the window comes from the scheduler: the logical date or data interval in Airflow, the partition key in Dagster, a variable passed to dbt. A step that calls `current_date` or `now()` in its SQL loads a different day when rerun late. Pass the original run's date explicitly, or clear the original run in the scheduler so it keeps its interval, and say which you did.

When several runs have failed in a row, count the missed windows. One rerun covers them only if the step is incremental from a watermark. A step that loads one date per run needs one run per missed date, oldest first.

## Rerun commands in dbt

- `dbt retry` reruns only what errored, failed or was skipped in the last invocation, from `target/run_results.json`. After a test failure it reruns the test and the skipped models. It does not rebuild the model the test failed on, so it cannot fix a data failure, and it does not append to that model either.
- `dbt build --select <model>+` rebuilds the model and everything after it. On an append model this is the command that duplicates.
- `--full-refresh` drops and rebuilds an incremental model from its sources. It removes duplicates the model created itself. It also discards history the sources no longer hold, and it costs a full scan. Check that the sources still have every period the table has before proposing it.

## Cleaning up before a rerun

Every cleanup is a write. Show it in full with the row count it will remove, from a `SELECT count(*)` using the same `WHERE`, and wait for approval.

Prefer the narrowest one that works: delete the failed run's window from the target and rerun that window; or restore the table to its state before the failed run from a snapshot, clone or time travel, and rerun. Check the warehouse's retention window before promising a restore. Deduplicating in place is the last choice: it needs a rule for which copy to keep, and when the copies differ that rule is a business decision.

After the rerun, run the failing test unedited and compare the window's row count with the source.
