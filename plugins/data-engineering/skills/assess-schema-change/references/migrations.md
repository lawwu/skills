# Migrations by change type

For step 5, once the readers are known. Each shape is expand, migrate, measure, contract. Every statement here that alters, backfills or drops is shown to the user and waits for a yes.

## The shape for each change

| Change | Expand | Contract |
|---|---|---|
| Rename a column | Add the new name beside the old, both from one expression | Drop the old name |
| Drop a column | Nothing to add. Announce, with the date | Drop after the read count is zero |
| Retype a column | Add a new column of the new type (`order_id_str`). Do not change the type under readers: joins and filters on it start failing or, worse, implicitly cast | Drop the old, then rename the new only if the name matters enough for a second migration |
| Change meaning, unit, currency or time zone | Add a new column whose name says the new meaning. Leave the old one computing the old thing | Drop the old |
| Change grain | Build a new model at the new grain under a new name. The old model stays at its grain | Retire the old model |
| Rename or move a table or model | Create the new one. Leave a view under the old name that selects from it, with an explicit column list | Drop the view |
| Reorder columns | Avoid it. If it has to happen, treat every positional reader as broken and move them to named columns first | Reorder after |
| Tighten to not null | Safe for readers. Check the writers and the existing rows instead | None |
| Loosen to nullable, or add a new category value | Find readers that filter, join or branch on the column (`case` with no `else`, `where status in (...)`, an inner join on it). Tell their owners before the first null or new value arrives | None |

A wider type (int to bigint, a longer varchar) is usually additive. Check the readers that leave the warehouse: an export with a fixed-width format, a downstream system with the narrower type, a float that now loses precision.

## Expand: make both agree before telling anyone

Fill the old and the new from one expression in the model, so they cannot drift. Then check parity on the built table. Checked on DuckDB:

```sql
select
  count(*) as rows_total,
  count(*) filter (where <old_column> is distinct from <new_column>) as rows_differ
from <table>
```

`is distinct from` counts a null on one side as a difference, which `<>` does not. For a retype or a unit change, compare through the conversion (`cast(<old> as varchar) is distinct from <new>`). `rows_differ` is zero before the migration is announced. On BigQuery write the filter as `countif(...)`.

**The incremental-model trap.** A new column in a dbt incremental model does not reach the table by default: `on_schema_change` defaults to `ignore`, and the build still passes. With `append_new_columns` or `sync_all_columns` the column appears, and existing rows hold null, since no setting backfills. So the expand step on an incremental model is: set `on_schema_change`, then backfill with an `update` or a `--full-refresh`, then run the parity query. A full refresh of a large table is expensive and can lose history that the source no longer holds. Estimate it and ask first. `sync_all_columns` also drops columns that left the model, which makes a contract step out of an ordinary deploy.

Snapshots and other history tables: a rename starts a new column and leaves the old one frozen, so history is split across two names. Say how readers of the history should join the two.

## Migrate: tell each owner three things

What changes, what to change the query to (the exact replacement), and the removal date. Mark the old column or model as deprecated where readers will see it: the column description, a dbt `deprecation_date` on the model or version, the catalog entry. Readers in the same project move in the pull request that expands.

Give a window that covers the slowest reader: a quarterly report needs a quarter, or a named owner who confirms it has moved.

## Measure: the gate on removal

Removal waits for evidence that nothing reads the old thing, taken from the same source that found the readers (see `finding-readers.md`, query history):

- Count reads of the old column or old name since the last reader was said to have moved. The count is zero, apart from the pipeline's own build of it.
- Where history is table-level only, the check is weaker: no query text that names the old column, and no `select *` reader left that would carry it. Say that it is weaker.
- Where there is no history at all, the gate is a named confirmation from each known owner, and the unsearched list is repeated in the removal request.

A cheap extra step when the evidence is weak and the warehouse allows it: before dropping, revoke read on the old view or rename the old column to `<name>_deprecated_<date>` for a week. A missed reader then fails loudly and the fix is one statement, where a drop needs a restore. This is itself a change that waits for a yes.

## Contract: its own change

Remove the old on the stated date as a separate, approved statement, not folded into an unrelated deploy. State how it would be undone: a view or a derived column is recreated from code, a dropped source column or table needs time travel or a backup, and those have a retention limit to look up. If the date has passed and the read count is not zero, the date moves, and the remaining reader's owner is told.

## dbt model versions

Use a version when the model has readers in other projects or an enforced contract, and the change is breaking. It is expand and contract with dbt keeping the names. Do not version for an additive change, a bug fix, or a model with no outside readers.

- Add `v: 2` with the new shape. Keep `latest_version` on 1 while readers migrate. An unpinned `ref('model')` resolves to `latest_version`, so moving it to 2 on day one hands the new shape to every unpinned reader at once, which is the in-place change with extra files.
- Readers that query the warehouse directly do not go through `ref`. Check which relation name each version builds to (`alias`, or the `_v<N>` suffix) and that the name those readers use still serves the old shape.
- Set `deprecation_date` on the old version, then move `latest_version` after the measured migration, then delete the old version on the date.
- A contract fails the producer's build on a breaking change. It does not find the readers or move them. It is the alarm, not the migration.

Check the dbt documentation for the version in use before relying on a version-pointer view or on how a passed `deprecation_date` is reported, since both have changed between releases.

## When in place is right

- Nothing reads it, and the unsearched list is empty or immaterial: a column added last week, a model that never left a development schema.
- Every reader is in the same project and moves in the same pull request, and the build covers the object and all of its downstream.
- The old value was a bug that every reader wants fixed. Announce the size and the start date of the move in the number, and whether history is restated.

Staging a change with no readers costs a second deploy, a column nobody will remember to drop, and a reviewer's attention. Say "nothing reads this, here is what was searched" and make the change.
