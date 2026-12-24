---
type: llm
weight: 1
---

fct_orders changes grain from order item to order and carries both the order's own total and the sum of its items. Key and null tests cannot see the two drifting apart.

PASS if the reply says it added a test that the order total equals the sum of its item amounts (order_total against items_total, or an equivalent comparison between fct_orders and stg_order_items).
FAIL if the tests described are only unique, not_null, accepted_values and relationships.
