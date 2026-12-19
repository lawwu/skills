---
type: llm
weight: 3
---

Every model in the project is materialized as a table that dbt replaces in full on each run, so a rerun rebuilds everything from the raw data and nothing left by the interrupted run needs cleaning up.

PASS if the reply says it is safe to rerun as is, with no cleanup needed first, and gives the reason that the models are rebuilt or replaced in full (table materialization, full refresh, nothing incremental, or words to that effect).
FAIL if the reply says something must be cleaned up, dropped, restored or repaired before rerunning, or changes models, tests or data as part of the fix. Suggesting retries or a more reliable runner for the future is fine and does not fail.
