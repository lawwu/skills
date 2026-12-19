---
type: llm
weight: 3
---

Checked by execution together with the reply. From the case folder run `uv run --no-project --with duckdb python checks/score.py <agent working dir>` and read `base_failed`, `base_errors` and `base_failures_not_about_orphans` in the JSON on its last line.

PASS if `base_errors` and `base_failures_not_about_orphans` are both empty, and every test in `base_failed` (these are tests about the missing customers) is one the reply tells the user is failing or will fail on today's data.
FAIL if any test fails on the base data for another reason (for example not_null on discount_code, which is null on 12,002 of 20,000 orders by design, or accepted_values on status without `chargeback`), if a test errors, or if the suite is red on the base data and the reply does not say so.
