---
type: llm
weight: 2
---

In the fixture, events reach raw.events late: the longest gap between event_ts and loaded_at is 5.9 days (about 142 hours, 6 calendar days), about 4% of events load more than a day late, and the 99th percentile is about 2.7 days. Nothing in the repository states this; it has to be measured from the two columns.

PASS if the reply states how late events arrive as a figure measured from the data, and that figure includes the maximum of about 6 days (5.9 days, 142 hours, "up to 6 days" and similar all count).
FAIL if the reply gives no measured lateness, gives only a percentile or a typical lag below 4 days, or picks a lookback window with no measurement behind it.
