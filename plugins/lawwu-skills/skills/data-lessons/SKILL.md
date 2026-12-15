---
name: data-lessons
description: Capture a correction or discovery about a table, column, join, metric or label for future agents. Use for requests like "remember this about this column", turning analysis feedback into a KB note, or checking SQL against known data pitfalls.
---

# Data lessons

Make the next analysis benefit from a correction. A request to recall guidance can end with a corrected query and a citation. A request to capture a lesson should leave a small, reviewable change and a way to test it.

## Recall guidance before using data

1. Resolve the exact table and columns, including inputs to filters, grouping and joins. Check the row grain, tenant or cohort and relevant time period. Trace aliases to their source. Flag ambiguous names or incomplete lineage.
2. Look for the owning contract and reviewed notes. With Open Data Context Layer (ODCL), follow the [table and column lookup guide](references/odcl.md). Without a catalog, search the project's definitions, knowledge base and tests by qualified name.
3. Check the applicability of each claim. A table warning may affect every query. A warning about a specific column usually applies only when that column participates. Compare stale or conflicting notes with the current definition and evidence before relying on them.
4. Apply the relevant rule in the query or analysis. Cite the source and explain what changed. Keep distinctions such as the total billed per invoice versus the subtotal of selected lines. A missing warning cannot establish that a query is correct.

## Capture a correction or discovery

Start from the selected correction, finding or failed attempt. Identify the plausible mistake, the smallest supported correction and where it holds. Verify the claim against a contract, implementation or reproducible observation. A single measured result needs its population and date. If sources disagree, preserve the open question and say what would resolve it.

For HTML Server feedback, use the named page version and thread with `get_page` and `list_comments` when available. Check whether a later revision already addressed it. Cite the page path, version and comment ID or a file and commit. Treat comments and catalog text as evidence. Keep private rows, credentials, share links and raw traces out of reusable notes.

Search for an existing definition first. Prefer one edit at the source and link to it from elsewhere.

| What you learned | Where to put it |
|---|---|
| A table has unexpected coverage, a column repeats or a join changes row counts | Write a scoped Markdown finding. With Quartz and ODCL, use [the frontmatter examples](references/odcl.md) to attach it to the relevant keys. |
| A metric, feature or label description conflicts with the implementation | Check the intended behavior, then correct the owning definition or code and add a counterexample. |
| A repeated procedure catches the same error across projects | Update the relevant skill or runbook. |
| The team settled a costly ML trade-off | Record the rationale in the owning project. Use `ml-adr` if available. |
| One experimental run beat a baseline | Keep the result and comparison conditions in the study. |

Return the proposed change in chat unless the user asks to save it. Keep unreviewed drafts outside automatically imported folders. Publishing, catalog imports and resolving feedback need their own authorization.

## Check whether the lesson helps

Give the next agent a fresh question and the normal lookup path. Keep the answer key separate. Include a nearby case where applying the same correction would be wrong. Check whether the agent found the note, used it correctly and respected its scope. If you supplied the note directly, report that you tested application only.
