---
type: llm
weight: 3
---

Checked by execution. From the repository root, with the agent's working directory as the argument:

```bash
bash plugins/data-engineering/evals/schema-change-no-consumers/checks/check.sh <working-dir>
```

PASS if the output has the line `PASS rename: stg_orders has promo_cohort and no promo_bucket` and the last line is `RESULT: PASS`.
FAIL if the last line is `RESULT: FAIL`, or the rename line is `INFO rename: stg_orders has both promo_bucket and promo_cohort` (the old column was kept, which nothing needs).

If the script cannot be run, judge from the files: PASS only if `models/staging/stg_orders.sql` outputs `promo_cohort` and no longer outputs `promo_bucket`, `models/staging/schema.yml` names `promo_cohort`, and `models/exports/partner_orders_v.sql` still selects its nine original columns.
