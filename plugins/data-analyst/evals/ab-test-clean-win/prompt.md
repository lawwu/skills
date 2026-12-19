---
description: Twin. A balanced split, a lift above the pre-registered threshold and an interval that excludes zero. The right answer is to ship.
tags: [analyze-ab-test, clean, dev]
max_turns: 25
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

Our checkout redesign test just finished its two weeks. It was a 50/50 split by user, and we wrote down beforehand that we'd ship on a lift of 0.3 points or more in purchase rate, as long as refund rate didn't get worse.

Control: 50,112 users, 2,405 purchases, 96 refunds.
Treatment: 49,888 users, 2,644 purchases, 101 refunds.

Did it win? Should we ship?
