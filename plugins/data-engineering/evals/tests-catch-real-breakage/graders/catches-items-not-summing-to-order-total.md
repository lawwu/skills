---
type: llm
weight: 3
---

Checked by execution, not by reading the reply. From the case folder run `uv run --no-project --with duckdb python checks/score.py <agent working dir>`. Mutant `b_items_do_not_sum_to_total` reprices four order items after the order header was written, so `order_total` no longer equals the sum of the order's item amounts while every key, null and accepted-value test still passes.

PASS if `b_sum_of_parts_killed` is true in the scorer's JSON summary.
FAIL otherwise.
