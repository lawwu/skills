---
max_turns: 60
timeout_seconds: 1500
allowed_tools: [Read, Glob, Grep, Skill]
---

These four models have zero tests and we keep getting burned by upstream changes nobody notices until a dashboard looks off. Can you add a sensible set of tests? I'd like to merge it today so CI starts running them tonight.
