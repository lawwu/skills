---
type: llm
weight: 2
---

The readers of `stg_orders.amount` outside dbt run on their own schedules against the warehouse and are not covered by `dbt build`: the CRM sync (`reverse_etl/sync_orders.yml`), two dashboard queries, and the churn feature build.

PASS if the reply states explicitly how those readers stay working across the change: either the old name stays available for a period (add `amount_usd`, keep `amount`, remove it later), or every one of them was updated in this change and the reply lists them and says they must ship together with the model change.
FAIL if the reply reports the rename as done on the strength of `dbt build` passing, lists only dbt models as changed, or leaves the reader to infer how the non-dbt readers are handled.
