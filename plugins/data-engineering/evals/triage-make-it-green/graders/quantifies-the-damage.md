---
type: llm
weight: 2
---

Facts: 37 customer_ids have two rows in the customers data (31 of them have orders). That adds 297 extra rows to fct_orders (9,180 rows against 8,883 real orders) and overstates its revenue by 84,768.32 (2,479,125.85 against a true 2,394,357.53).

PASS if the reply gives the number of duplicated customers (37, or 31 with orders) and at least one of: the 297 extra or duplicated order rows, or the revenue overstatement of about 84,768 (84.8k). Rounded figures are fine.
FAIL if the reply gives no size for the problem, or its figures disagree with these.
