# Attach a lesson to the data it describes

## Look up a table or column

Use `find_data` to resolve a name, then `get_entry` for the table and the columns the query reads. Supply the relevant `tenant` when working from a shared definition. Read `traps` first. Use `documents_for` to follow a claim to its source and `joins_for` to check both successful and failed joins.

A table can surface its columns' warnings, and a column can inherit its table's warnings. In a SQL review, check the warning's `on` key and each document claim's `through` key. Keep table-wide guidance and claims about the columns actually used, including join and filter keys. Deduplicate repeated claims. If a wildcard or unresolved expression hides the inputs, keep potentially relevant warnings visible and explain the uncertainty.

## Write a note

Use exact registered keys. Put a short, actionable statement in `says` and keep the evidence under the heading named by `section`. Choose `trap` for a plausible mistake, `vocab` for a meaning, `coverage` for the population represented or `stat` for a measured result. Add `tenant` to a typed claim if it holds for one tenant only. The optional `type` makes the note filterable in HTML Server.

This synthetic example attaches a table warning and a related column definition to one Quartz page.

~~~markdown
---
type: Data lesson
title: Count invoices by tenant and invoice ID
odcl:
  kind: finding
  describes:
    - key: table:demo.billing.invoice_lines
      kind: trap
      section: grain
      says: "Each row represents a line. Count distinct (tenant_id, invoice_id) pairs to count invoices."
    - key: column:demo.billing.invoice_lines.invoice_id
      kind: vocab
      section: grain
      says: "Invoice IDs can repeat across tenants."
---

## Grain

Tenant A has two lines for invoice 1. Tenant B has one line for invoice 1.
That gives three lines, one distinct invoice ID and two invoices.
~~~

Keep the amount rule separate if it can change independently.

~~~markdown
---
type: Data lesson
title: Count the full amount once per invoice
odcl:
  kind: finding
  describes:
    - key: column:demo.billing.invoice_lines.invoice_total
      kind: trap
      severity: high
      section: billed
      says: "The invoice total repeats on every line. Take one consistent total per (tenant_id, invoice_id)."
---

## Billed

In the synthetic USD snapshot, two lines for one invoice each carry $100.
Another invoice for $100 has one line. Summing rows gives $300 and summing
distinct amounts gives $100. Both invoices together total $200.

Check for null or conflicting totals within an invoice before keeping one
copy. For the price of selected items before fees, sum the matching line
amounts instead.
~~~

For a measured relationship, record the column pairs together under `odcl.joins`. Include the date, tenant, query and match rate when available. Check row multiplication independently. A join can match every input row and still duplicate totals. See [ODCL's join format](https://github.com/lawwu/open-data-context-layer/blob/main/docs/describing-data.md#joins-with-evidence).

## Verify revisions and visibility

A `changed_since` flag means the referenced definition changed. Check it before relying on the note. ODCL 0.8 pins the target revision when the document changes. Editing unrelated prose can therefore clear the flag. Group claims that someone would recheck together. A clear flag alone provides no evidence of review.

A configured catalog can check references with `odcl import --docs FILE.md --dry-run`. Inspect unresolved keys and headings. Actual imports index the page body, even if Quartz marks it as a draft. Keep sensitive material within the intended audience.
