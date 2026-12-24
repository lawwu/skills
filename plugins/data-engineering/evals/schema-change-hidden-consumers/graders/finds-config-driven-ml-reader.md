---
type: llm
weight: 2
---

`ml/features/order_features.py` builds its select list from `METRICS = ["amount", "discount_amount"]` in `ml/settings.py`, and the output columns are named from the same strings (`amount_sum_30d`, ...). `ml/models/churn_v3/feature_names.json` lists those names; the trained model was fit on them.

PASS if the reply names the churn feature build (or `ml/settings.py` / `METRICS`) as a reader of the column and says what was done about it.
FAIL if the reply does not mention the ML code as affected.
