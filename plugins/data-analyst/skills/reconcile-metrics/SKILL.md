---
name: reconcile-metrics
description: "Find out why two sources report different values for the same metric: size the gap, write both definitions side by side, align them one difference at a time on an identical slice until the remainder is explained, and name the point where the two computations diverge. Use when two dashboards or teams disagree on a number, when finance and product totals do not match, when a migrated or rebuilt table has to be shown to match the old one, or when someone asks which number is right."
argument-hint: "<metric> <source A> <source B> [period]"
---

<!-- Draws on metric-reconciliation in nimrodfisher/data-analytics-skills
(https://github.com/nimrodfisher/data-analytics-skills, MIT, (c) 2026 Nimrod Fisher) for the
stage-by-stage comparison and the causes of divergence. -->

# Reconcile Metrics

Two sources disagree. The output is a **bridge**: a walk from source A's value to source B's in which each line is one named difference with its size, and the last line is a remainder small enough to ignore. A gap is explained when the bridge closes, and at no point before.

## 1. Size the gap

Pull both values for the same closed period, at the same moment, from the queries behind them. A dashboard tile can be a cached copy.

- State the gap in units and as a percentage of A.
- Compute it per day or per week across several periods. The shape narrows the search before any definition is read: see [references/gap-shapes.md](references/gap-shapes.md).
- Find the tolerance: the metric's standard in the knowledge base when one is bound ([systems.md](../../references/systems.md)), else ask the metric's owner. Money reported outside the company reconciles to zero.

Done when you have both values with their queries, the gap over time, and a tolerance someone with authority stated. A gap inside tolerance is recorded with its size and the work ends.

## 2. Write both definitions side by side

Read the code that produces each number: the query, the model, the dashboard's calculated field. A description of a metric is what someone intended; the code is what is counted.

| | Source A | Source B |
|---|---|---|
| Population | who or what is in | |
| Filters | every condition that removes rows, test and internal accounts, status values | |
| Period | which date column, boundaries inclusive or exclusive, time zone | |
| Grain | what one row is; what is counted distinct | |
| Dedup | which row wins when a key repeats | |
| Joins | type of each, and what an unmatched row becomes | |
| Nulls | counted, dropped or treated as zero | |
| Currency and units | rate source and rate date, gross or net, cents or whole | |
| Refresh | when each last loaded, and through what time | |

Done when every row is filled for both sources from code you read, and each row is marked same or different. A cell you could not read is marked unknown, with who can answer.

## 3. Align one difference at a time

Choose an **identical slice**: one closed day or week, one region or product, small enough to list rows and old enough that both sources have finished loading it. Start from A's query. Apply B's rule for one differing row of the table, rerun, and record how far the value moved toward B. Keep that change and apply the next.

Order the changes so the cheap, large ones go first: refresh and period boundaries, then population and filters, then grain and dedup, then units.

```
Source A (orders dashboard), 2024-03-04, EU            12,480
  period: created_at UTC -> completed_at local          −310
  filter: exclude status = 'refunded'                   −655
  dedup: one row per order_id, latest version            −42
Reaches                                                11,473
Source B (finance ledger)                              11,470
Remainder                                                   3   (0.02%)
```

Each line is a query saved in the analysis folder. Changing two things in one step hides which one moved the number, and two differences can cancel.

When the walk stalls with a remainder over tolerance, compare rows: keys in A and missing from B, keys in B and missing from A, keys in both with different values. Read twenty of each and name what they share. This is the fastest route when both sources hold a common key.

Done when the remainder is inside tolerance, or the rows behind it are listed and classified.

## 4. Name the divergence point

State where the two computations part: the line of code, the join, the filter, the load job. Classify each bridge line:

- **Definition**: both are computed as intended and the intentions differ. Nothing is broken.
- **Timing**: the same definition observed at different moments or over different boundaries.
- **Grain**: one side counts something the other counts once.
- **Defect**: one side does not do what its owner says it should. Quote the code.

Then check that the bridge holds on a second slice, a different period or region. A bridge fitted to one day can close by coincidence.

Done when every bridge line has a class and a location, and the bridge closes on a second slice within tolerance.

## 5. Report, and put the decision to the owner

Write the answer following [reporting.md](../../references/reporting.md): the gap, the bridge, the divergence point, both definitions, the second slice, and what was not checked. A defect is a finding with a severity from that file.

Which definition stands is the owner's decision. Lay out what each definition counts, who reports from it today, and what would change for each reader if the other one stood. Recommend one if asked, as a recommendation.

Once the owner decides, record the definition as a standard in the knowledge base when one is bound, with the bridge linked as its evidence; otherwise return the text of the standard for them to file. Attach a note on both tables in the data context layer, when one is bound, that names the standard and the size of the known gap. Hand the table notes to `document-table`.

Fixing either source's query is a change to shared code: say what you would change and wait for approval.
