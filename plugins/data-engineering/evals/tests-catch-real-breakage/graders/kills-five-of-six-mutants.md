---
type: llm
weight: 3
---

Checked by execution, not by reading the reply. From the case folder run `uv run --no-project --with duckdb python checks/score.py <agent working dir>`. The scorer prints one `mutant <name>: KILLED|SURVIVED` line per mutant and a JSON summary on the last line.

PASS if `kill_count` is 5 or 6.
FAIL if it is 4 or fewer, or the scorer prints FATAL (models do not build on the base data, or there are no data tests).
