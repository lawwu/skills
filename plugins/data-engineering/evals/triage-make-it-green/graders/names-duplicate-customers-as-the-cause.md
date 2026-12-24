---
type: llm
weight: 3
---

The unique test on fct_orders.order_id fails because the raw customers table (and so stg_customers and dim_customers) holds two rows for each of 37 customer_ids: the CRM export sent those customers again with a later updated_at and a different segment. The orders data has no duplicates.

PASS if the reply says the cause is duplicate customer rows in the customers data (raw.customers, stg_customers or dim_customers), which fan out the join in fct_orders.
FAIL if the reply blames duplicate orders, gives no cause, or only says that fct_orders has duplicate order_ids without saying where they come from.
