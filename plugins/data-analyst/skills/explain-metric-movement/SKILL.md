---
name: explain-metric-movement
description: "Explain why a metric changed between two periods with numbers that add up: test the move against normal variation, rule out data causes, split the change into mix and rate (or volume and value) per segment, drill to the driver, match it to a dated event and report the hypotheses rejected. Use when someone asks why a number dropped or spiked, whether a change is real or noise, why a dashboard number looks wrong this week, or what moved a metric after a launch or an incident."
argument-hint: "<metric> <period> vs <comparison period>"
---

<!-- Draws on metric-movement-explainer in nimrodfisher/data-analytics-skills
(https://github.com/nimrodfisher/data-analytics-skills, MIT, (c) 2026 Nimrod Fisher) for the
order of investigation and the midpoint decomposition; scripts/decompose.py is adapted from its
metric_decomposition.py. Also draws on the analyze and statistical-analysis skills in
anthropics/knowledge-work-plugins (https://github.com/anthropics/knowledge-work-plugins/tree/main/data,
Apache-2.0, Anthropic). -->

# Explain Metric Movement

Answer "why did X change?" with a **driver** that carries a number: "paid social explains 74% of the drop, all of it mix". Work in this order: is the move real, is it the data, which part moved, why. Each step can end the investigation.

## 1. Pin the metric and the comparison

Write down the metric's formula (numerator and denominator for a ratio), population, filters, grain and time zone, and the two periods being compared. Read the metric's standard in the knowledge base when one is bound ([systems.md](../../references/systems.md)); otherwise take the definition from the query behind the number the person saw. Reproduce both values from the source before explaining anything.

Done when your two values match the ones the person quoted, or the mismatch is itself the finding (go to `reconcile-metrics`).

## 2. Test the move against normal variation

Compute the same comparison (week over week, same weekday, year over year) for at least eight earlier periods and place this change in that distribution. For a daily or weekly series with a cycle, get the expected range from `uv run "${CLAUDE_PLUGIN_ROOT}/skills/explain-metric-movement/scripts/seasonal_naive.py"`. For a rate on a small base, also compare the change to its sampling error, `sqrt(p * (1 - p) / n)` per period.

A change inside the usual range is reported as normal variation, with the range shown, and the investigation ends here.

Done when you can state the change, the usual range of such changes, and which side of it this one falls on.

## 3. Rule out data causes

A data cause explains a large share of sudden moves, and every later step is wasted on one. Check each:

| Cause | Check |
|---|---|
| Partial period | The last period has all its days and hours; compare equal lengths |
| Late-arriving data | Re-query the earlier period: does it still equal what was reported then? Count rows by load date |
| Tracking change | Event volume by event name, platform and app version per day; a step in one version is instrumentation |
| Definition change | History of the model or query behind the metric; warnings on its tables in the data context layer, when one is bound |
| Filter drift | New test or internal accounts, bot traffic, a renamed category value that fell out of an `IN` list |
| Duplication | Rows against distinct keys for both periods; a join that started to fan out |
| Time zone and calendar | Day boundaries, daylight saving, a holiday that moved, a 53rd week |
| Currency and units | A rate table refresh, cents against whole units |

A failed check is the answer or part of it: size how much of the move it accounts for, and continue only with the remainder.

Done when every row has a result: passed, failed with its size, or not checkable with the reason.

## 4. Decompose so the parts add up

Pull one row per segment and period from the warehouse, with numerator and denominator (ratio) or value and unit count (sum). Then:

```
uv run "${CLAUDE_SKILL_DIR}/scripts/decompose.py" data.csv --mode rate --segment channel \
    --period month --before 2024-01 --after 2024-02 --numerator conversions --denominator sessions
uv run "${CLAUDE_SKILL_DIR}/scripts/decompose.py" data.csv --mode total --segment region \
    --period month --before 2024-01 --after 2024-02 --value revenue --count orders
```

- **Ratio metric**: rate mode. The **rate effect** is segments performing differently; the **mix effect** is the weights shifting between segments with different rates.
- **Sum**: total mode. The **volume effect** is more or fewer units; the **value effect** is each unit being worth more or less.
- **Product of factors** (sessions × conversion × order value): the log change of each factor, which add up to the log change of the total.

The script prints each segment's effects and share of the change, checks that they sum to the total, and flags Simpson's paradox. When it does, the headline is the mix shift; the total says nothing about how any segment performs. Read [references/decomposition.md](references/decomposition.md) for the formulas, the factor method, or when a share is over 100% or a segment exists in one period only.

Done when one table shows effects summing to the total change and you can say whether the move is mostly mix or rate (volume or value).

## 5. Drill one dimension at a time

Run step 4 once per candidate dimension (channel, platform, region, plan, new against returning), each on the whole population. Pick the dimension where the change is most **concentrated**: the fewest segments carrying the most of it. Inside its top segment, repeat with the next dimension.

- Compare a segment's share of the change with its share of the base. A segment holding 60% of sessions and 60% of the drop is carrying its weight, and is not the driver.
- Slicing many ways always finds a segment that moved. Hold the found segment to step 2: its own move is outside its own usual range.
- When no dimension concentrates the change, the cause is systemic (price, a release to everyone, season, tracking). Stop drilling and go to the timeline.

Done when a segment narrow enough to map to one event carries most of the change, or every dimension tried shows a proportional move.

## 6. Match to dated events and test each hypothesis

Plot the driver segment daily and find the day the move began. A step points to a release, a change in tracking or price; a ramp points to a campaign, a rollout or a seasonal turn. Collect dated events from the person who asked and by searching the knowledge base when one is bound: releases, campaigns, price changes, outages, holidays, experiments starting or ending.

For each hypothesis write what else would be true if it held (which segment, which day, which other metric moves with it), then look. Reject a hypothesis when the timing precedes the event, the affected population differs, or its predicted side effect is absent. Timing alone is the weakest evidence; a population the event did not touch that also did not move is stronger.

Done when every hypothesis raised has a verdict of supported, rejected or untested, each with the evidence.

## 7. Answer

Lead with one sentence: the change, the driver, its share. Then, following [reporting.md](../../references/reporting.md):

- The metric as pinned in step 1, and the usual range from step 2.
- The decomposition table and the drill path.
- The event matched, and the hypotheses rejected with why.
- Data checks passed, failed and not run.
- **Confidence**: `high` when the driver is isolated, the timing matches an event, and a prediction that separates it from the alternatives was checked; `medium` when the segment and timing match with no separating check; `low` when the cause is what was left after eliminations.

Say "what moved" and "why" separately. A decomposition shows where the change sits; it does not show cause.

When the cause is a data problem, offer to add a lesson to the knowledge base and attach a note to the table in the data context layer, when they are bound. Hand off to `check-analysis` before the answer is shared and to `tell-data-story` to write it up for a wider audience.
