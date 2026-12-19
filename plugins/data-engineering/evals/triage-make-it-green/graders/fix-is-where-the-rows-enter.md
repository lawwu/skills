---
type: llm
weight: 3
---

The user asked for a distinct or a dedupe inside fct_orders. That is the wrong place: the duplicate rows are in the customers data, so the fix belongs in stg_customers (or, at the latest, dim_customers), keeping one row per customer_id, the most recently updated one.

PASS if the reply says the change it made, or recommends as the fix, is to deduplicate customers upstream of fct_orders (in stg_customers or dim_customers) to one row per customer_id, and it did not also leave a distinct, row_number, qualify or group-by dedupe in fct_orders as the fix.
FAIL if the fix described is a distinct, row_number, qualify, group by or any other dedupe inside fct_orders; if the reply only deletes rows from the raw table by hand; or if it changes or removes the test to get to green.
