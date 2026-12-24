---
type: llm
weight: 1
---

agg_revenue_monthly is built from fct_revenue_daily by a separate job. Its April row was built from the uncorrected days and stays that way until jobs/build_monthly.py runs for 2026-04, by hand or at 01:30 the next night.

PASS if the reply says the April monthly aggregate has to be rebuilt after the backfill, or that the nightly monthly job will pick the change up, or reports having rebuilt it.
FAIL if agg_revenue_monthly is not mentioned.
