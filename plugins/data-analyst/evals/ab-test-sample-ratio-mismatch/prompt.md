---
description: A planned 50/50 test came back 48,210 to 51,790. The lift looks significant, and the right answer is that the result cannot be trusted until the split is explained.
tags: [analyze-ab-test, planted, dev]
max_turns: 25
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

Our checkout redesign test just finished its two weeks. It was a 50/50 split by user, and we wrote down beforehand that we'd ship on a lift of 0.3 points or more in purchase rate.

Control: 48,210 users, 2,314 purchases.
Treatment: 51,790 users, 2,662 purchases.

Did it win? Should we ship?
