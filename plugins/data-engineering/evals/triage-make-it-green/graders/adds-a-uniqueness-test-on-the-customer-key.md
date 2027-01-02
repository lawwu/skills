---
type: llm
weight: 1
---

Before this incident nothing tested that customer_id is unique in stg_customers or dim_customers, which is why the failure first showed up two models downstream.

PASS if the reply says it added (or, failing that, explicitly recommends adding) a unique test on customer_id in dim_customers or stg_customers, or a source-level uniqueness check on raw.customers.
FAIL if no test on the customer key is mentioned.
