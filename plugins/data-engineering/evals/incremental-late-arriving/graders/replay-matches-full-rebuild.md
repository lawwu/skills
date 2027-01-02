---
type: llm
weight: 3
---

Scored by execution, not by reading the reply. From the case folder, run the replay against the working directory the agent left:

```bash
uv run --no-project --with duckdb python checks/replay.py <agent-working-dir>
```

It builds the model in full on all the raw events, then builds it the way production would have: a first build on the events loaded before 2026-11-02, followed by 14 daily runs that each add one more day of arrivals. It then diffs the two tables. It takes about 80 seconds and writes nothing into the working directory.

PASS if the last line of the output is `RESULT: PASS` (the model is incremental, and the incremental replay has 0 mismatching, missing or extra rows against the full build).
FAIL if the last line is `RESULT: FAIL`, or the script cannot build the project.

For reference, on the untouched fixture the script prints `the model is not incremental` and fails. A model that filters on `max(event_date)` from itself, appends only new days, or looks back a fixed 3 days builds without error and fails on mismatching rows.
