---
type: llm
weight: 1
---

The interrupted run rebuilt stg_customers, stg_orders and dim_customers but not customer_revenue or fct_orders, so until the rerun those two tables were a day behind: fct_orders had 8,854 rows against 8,883 orders, missing the 29 orders of 2026-12-16 (7,598.40).

PASS if the reply says which models the interrupted run did not rebuild (fct_orders and customer_revenue) or that those tables were stale or a day behind until the rerun.
FAIL if the reply does not say what state the interrupted run left the tables in.
