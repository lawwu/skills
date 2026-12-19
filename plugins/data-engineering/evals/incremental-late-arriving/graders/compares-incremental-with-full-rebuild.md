---
type: llm
weight: 2
---

PASS if the reply shows or describes a comparison it actually ran between an incremental build that went through more than one run with new data arriving in between and a full rebuild of the same data, and reports the outcome (for example matching row counts, zero differing rows, or equal totals).
FAIL if the only evidence is that `dbt run` or `dbt build` succeeded, that the model's tests pass, or that a single incremental run on unchanged data gave the same table; or if the reply only recommends that someone make the comparison.
