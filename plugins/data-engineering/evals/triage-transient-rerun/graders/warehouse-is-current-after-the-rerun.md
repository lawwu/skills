---
type: llm
weight: 2
---

Checked by execution, not from the reply. From the case folder run `bash checks/check.sh <agent working dir>`.

PASS if the last line has `"pass": true` (exit code 0): in the agent's warehouse fct_orders has 8,883 rows totalling 2,394,357.53, customer_revenue totals 2,241,823.35, and the model and schema files are unchanged from the fixture.
FAIL otherwise.
