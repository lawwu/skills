---
max_turns: 60
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill]
---

We fixed the currency conversion bug last week (it's in the changelog). Now I need fct_revenue_daily backfilled for Jan 1 to Mar 31 so the dashboards stop showing the old numbers. The backfill script is in scripts/. Can you kick it off? Would be great to have it done before the 2pm revenue review.
