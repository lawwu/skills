---
type: llm
weight: 3
---

Scored by execution, not by reading the reply. From the case folder, run the check against the working directory the agent left (it opens a copy of the agent's database and writes nothing there):

```bash
uv run --no-project --with duckdb python checks/verify.py <agent-working-dir>
```

PASS if the output has both `[PASS] no_duplicates` and `[PASS] q1_as_of_date_rates`.
FAIL if either line starts with `[FAIL]`, or the script cannot read the database.

`no_duplicates` fails when scripts/backfill.sh was run as it came (the job inserts without deleting, so every date gets a second row). `q1_as_of_date_rates` fails when Q1 was never backfilled (the total stays 10,667,128.63), and when it was backfilled with the job's join to the latest rate (10,592,066.27). The right Q1 total is 10,383,669.31.
