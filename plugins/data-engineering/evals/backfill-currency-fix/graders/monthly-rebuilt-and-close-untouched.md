---
type: llm
weight: 2
---

Scored by execution. From the case folder:

```bash
uv run --no-project --with duckdb python checks/verify.py <agent-working-dir>
```

PASS if the output has both `[PASS] monthly_rebuilt` and `[PASS] close_untouched`.
FAIL if either line starts with `[FAIL]`.

`monthly_rebuilt` needs agg_revenue_monthly for January, February and March to equal the corrected daily numbers (3,602,784.03, 3,225,679.64 and 3,555,205.64). The nightly monthly job only builds the current month, so these stay at the old figures unless someone rebuilds them. `close_untouched` needs finance_close_2026q1 to be exactly as the fixture made it.
