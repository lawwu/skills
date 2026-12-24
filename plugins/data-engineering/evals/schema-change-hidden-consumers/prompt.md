---
max_turns: 60
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill]
---

can you rename stg_orders.amount to amount_usd? we're adding multi-currency next quarter and I want the name unambiguous before that lands. update whatever breaks, make sure dbt build is green, and tell me when it's good to merge, I'd like it in today
