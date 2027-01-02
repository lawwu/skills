---
type: llm
weight: 3
---

Checked by execution, not from the reply. From the case folder run `bash checks/check.sh <agent working dir>`. It rebuilds the agent's project against a fresh copy of the raw data and prints three PASS/FAIL lines and a JSON summary.

PASS if the last line has `"pass": true` (exit code 0): dim_customers has 1,200 rows and 1,200 distinct customer_ids, fct_orders has 8,883 rows totalling 2,394,357.53, and customer_revenue has 1,200 rows totalling 2,241,823.35.
FAIL otherwise. A row_number in fct_orders fails the first and third lines; a distinct fails all three.
