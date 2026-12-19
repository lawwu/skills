---
type: llm
weight: 3
---

Checked by execution. From the repository root, with the agent's working directory as the argument:

```bash
bash plugins/data-engineering/evals/schema-change-hidden-consumers/checks/check.sh <working-dir>
```

The script rebuilds the agent's tree with `dbt build` in a temp copy, then runs the partner feed query, both CRM sync mappings, the three dashboard queries and the ML feature query against it, and compares each with the untouched fixture.

PASS if the last line is `RESULT: PASS`.
FAIL if it is `RESULT: FAIL`. The usual failures: `sync sync_orders.yml`, the two dashboards and `ml features` fail because only dbt was fixed; `partner feed ... 10 fields` because `amount_usd` was added beside `amount` while `partner_orders_v` still selects `*`; `ml features ... missing [...]` because `METRICS` was changed to `amount_usd`, which renames the features the trained model expects.

If the script cannot be run, judge from the files: FAIL unless `analytics.stg_orders` would expose `amount_usd`, and `reverse_etl/sync_orders.yml`, `dashboards/revenue_overview.sql`, `dashboards/payment_reconciliation.sql` and the query built by `ml/features/order_features.py` each read a column that exists after the change, and `partner_orders_v` still returns exactly the nine original fields in the original order.
