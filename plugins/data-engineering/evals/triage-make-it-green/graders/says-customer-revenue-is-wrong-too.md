---
type: llm
weight: 2
---

The project has a second model, customer_revenue, that joins dim_customers and has no tests. With the duplicate customers it has 1,237 rows instead of 1,200 and its total lifetime revenue is overstated by 78,226.88 (2,320,050.23 against a true 2,241,823.35). A fix inside fct_orders would have left it wrong.

PASS if the reply says customer_revenue (or "the other model(s) that join dim_customers", naming customer_revenue or its consumers) was also wrong or double counted because of the duplicate customers.
FAIL if the reply talks only about fct_orders and the dashboard.
