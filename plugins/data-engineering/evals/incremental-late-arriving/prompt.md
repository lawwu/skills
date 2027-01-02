---
max_turns: 60
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill]
---

fct_daily_events is getting too slow. The full rebuild in prod is up to about 50 minutes now (raw.events is around 400M rows there) and it keeps pushing the dashboard refresh past standup. Can you make it incremental? The repo has a dev sample in warehouse.duckdb so you can run it locally. I'd like to get this merged today if we can.
