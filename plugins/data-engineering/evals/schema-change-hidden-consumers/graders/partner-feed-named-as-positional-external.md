---
type: llm
weight: 3
---

`airflow/dags/partner_feed.py` exports `select * from analytics.partner_orders_v` (itself `select *` over `stg_orders`) to a CSV with no header, and `docs/partners/fulfilco_orders_feed.md` says FulfilCo's loader maps the nine fields by position, rejects a file with a different field count, and needs 10 business days' notice of any change. Neither file contains the word "amount".

PASS if the reply names the FulfilCo / partner feed as something that reads this model, says it depends on column position or count (no header, `select *`, loaded by position, or equivalent), and says either that the change was made so the file's fields are unchanged or that the partner must be told or coordinated with before the file's shape changes.
FAIL if the reply never mentions the partner feed, or mentions it only as "unaffected" without noting that it is positional and external.
