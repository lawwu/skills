# What the shape of a gap says

Compute `A − B` and `A / B` per day (or per week) over several periods, and by one or two dimensions, before reading any code. Start the walk in step 3 with the cause the shape points to.

| Shape of the gap | Likely cause | Check |
|---|---|---|
| Constant ratio in every period | A filter or a population rule on one side; a unit or tax difference (gross and net) | Group both by the suspected column and compare category by category |
| Constant absolute amount | A fixed set of rows on one side: a test account, a legacy customer, a manual adjustment | Row comparison on keys |
| Zero in total over a long window, non-zero per day, alternating sign | Date column or time zone: the same rows land on neighbouring days | Sum over a week; shift one side by the offset and recompute |
| Large on the most recent days, shrinking to zero for older ones | Refresh lag or late-arriving data on one side | Compare load times; requery tomorrow |
| Appears from one date on | A change in a definition, a schema or a pipeline on that date | History of both models around the date |
| Grows steadily over time | Rows accumulate on one side: soft deletes kept, slowly changing dimension rows joined without a validity date | Count rows per key in the joined result |
| One side is a multiple (2×, 3×) for some keys | Fan-out: a one-to-many join before a sum | Rows against distinct keys before and after each join |
| Confined to one segment (a country, a currency, a platform) | A mapping table missing a value; a currency rate; platform-specific tracking | Compare the list of segment values on both sides, including null |
| Confined to month ends or quarter ends | Period boundary inclusive on one side; accrual against cash timing | Rows dated on the boundary day |
| Small and noisy, no pattern | Rounding at different stages; distinct counts approximated on one side; sampling in an analytics tool | Whether either source samples or uses an approximate distinct count |

## Causes that hide

- **Counts that are not additive.** Distinct users per day summed over a week is larger than distinct users for the week. Two sources that aggregate at different grains disagree with no row missing.
- **Inner join against left join.** Rows with no match in a dimension vanish on one side. The gap equals the unmatched rows, which the null segment shows.
- **Null in a filter.** `status <> 'cancelled'` drops rows where status is null. The other side may keep them.
- **Currency rate date.** Converting at the transaction date, the month-end rate and today's rate gives three totals.
- **Dedup order.** "Latest row per key" depends on the ordering column; ties resolve differently in each engine.
- **Attribution window.** Marketing sources credit a conversion to a click within a window; a product source counts the conversion on its own date.
- **Two differences that cancel.** A total that matches is not proof the definitions match. Check at least one dimension below the total.
