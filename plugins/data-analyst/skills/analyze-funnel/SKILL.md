---
name: analyze-funnel
description: "Measure a conversion funnel: define the steps, the unit, the ordering rule and the conversion window, count entrants whose window has closed, report step and overall conversion with counts and time to convert, rank leaks by users lost, and compare segments without mix traps. Use when someone asks where users drop off in signup, checkout, onboarding or activation, why conversion is low, how the funnel differs by channel or device, whether a release hurt one step, or for a baseline before an experiment."
argument-hint: "<step 1> > <step 2> > ... [window]"
---

<!-- Draws on funnel-analysis in nimrodfisher/data-analytics-skills
(https://github.com/nimrodfisher/data-analytics-skills, MIT, (c) 2026 Nimrod Fisher) for the
step and window definitions and ranking leaks by value lost. Simpson's paradox and small-sample
cautions follow the statistical-analysis skill in anthropics/knowledge-work-plugins
(https://github.com/anthropics/knowledge-work-plugins/tree/main/data, Apache-2.0, Anthropic). -->

# Analyze Funnel

A funnel number is produced by four choices as much as by users. Fix the choices first, then count.

## 1. Define the funnel

- **Steps**: the ordered events, each one a deliberate action with a name in the event data. A page view that fires on load inflates its step.
- **Unit**: user, session, account or order. A user funnel answers "do people get there eventually"; a session funnel answers "does one visit get there". One user with five sessions and one purchase converts at 100% in the first and 20% in the second. Count one unit throughout.
- **Ordering**: **strict** means step k counts only when it happens after step k−1 for that unit; **loose** means the unit did each step at any time in the window. Strict is the default. Loose over-counts when steps repeat or can be reached out of order.
- **Window**: how long after entering the funnel a unit has to finish (one session, 24 hours, 7 days). Set it from the time-to-convert distribution, long enough to hold about 95% of eventual converters.
- **Entry**: a unit's first step-1 event in the analysis period, unless the question is about every attempt.

Check the metric's standard in the knowledge base when one is bound ([systems.md](../../references/systems.md)): a team that reports "checkout conversion" already has these choices made.

Done when steps, unit, ordering, window and entry rule are written in one line that the person who asked accepts.

## 2. Count units whose window has closed

Compute in the warehouse and pull back one row per step (per segment, if any). [references/funnel-sql.md](references/funnel-sql.md) has the strict-order, windowed pattern; read it before writing the query, and pass the result to `review-sql`.

Admit only entrants whose full window has elapsed before the data's last complete moment. An entrant from yesterday in a 7-day funnel has had one day to convert, so including them lowers every later step and makes the newest period look worst. This is the same right-censoring as an immature cohort.

Done when each step has a count of distinct units, the entry period ends at least one window before the data does, and step 1 reconciles to an independent count of that event.

## 3. Look for instrumentation gaps before reading rates

Under strict ordering, counts cannot rise from one step to the next. Under loose ordering, or in counts taken from a dashboard, a step with more units than the one before it is a tracking finding, and so is a step-to-step rate near 100% or near 0%. Usual causes:

- An event that fires on one platform or app version only. Count each step's event by platform and version.
- A step that can be skipped (saved payment method, deep link, single sign-on) so that later steps are reached without it.
- An event fired client-side and blocked or lost, next to one recorded server-side.
- A unit that changes identity mid-funnel: anonymous id before login, user id after.

Report each as a finding with a severity from [reporting.md](../../references/reporting.md), and either repair the definition (make the step optional, stitch identities) or mark every rate downstream of the gap as unreliable.

Done when every step's event has been counted by platform and version, and each anomaly is explained or reported.

## 4. Conversion, leaks and time

Build one table: step, units, **step conversion** (units at k over units at k−1), **overall conversion** (units at k over units at step 1), units lost at the step.

- Rank leaks by **units lost**, then by what recovering them is worth: units lost × conversion of the remaining steps × value per conversion. A 60% drop at a step 200 users reach matters less than a 15% drop at a step 40,000 reach.
- A drop is a leak only against a reference: the same step in an earlier period, another segment, or the step's own history. Top-of-funnel steps lose most units in every product.
- **Time to convert**: median, 75th and 95th percentile between consecutive steps, among units that converted within the window. A long tail at one step is friction even when its rate looks normal. A large share converting just inside the window means the window is cutting converters off: lengthen it and recount.

Done when the table has counts beside every rate and the top leak is named with units lost and its reference.

## 5. Compare segments and periods

Run the funnel per segment (channel, device, new against returning, plan) with segment fixed at entry.

- Overall conversion can fall while every segment's conversion holds or rises, when entrants shift toward a low-converting segment. Before saying a step got worse, split the change into mix and rate with `explain-metric-movement`; the method and the Simpson's paradox case are in [decomposition.md](../explain-metric-movement/references/decomposition.md).
- Compare segments step by step to find where the worst one parts from the best. The step where they diverge is more useful than the gap in overall conversion.
- Comparing two periods, hold the definition and the window fixed and compare entry cohorts, each with a closed window.
- A segment with under about 30 conversions at a step is shown with counts. Scanning many segments turns up a "worst" one by chance; hold it to the same step in a second period.

Done when each segment comparison states whether the difference is rate, mix or both, with counts.

## 6. Answer

Lead with the leak: the step, the units lost, and what it is compared against. Then, following [reporting.md](../../references/reporting.md):

- The funnel definition from step 1 and the entry period.
- The funnel table and time to convert.
- The segment comparison and any mix effect.
- Instrumentation findings, with the rates they affect.
- What was not checked.

A funnel shows where units stop, and nothing about why. Offer the reasons as hypotheses with the evidence that would test each (session recordings, error logs, a comparison across versions).

Hand off to `design-experiment` to test a fix, with this funnel's step conversion as the baseline rate; to `build-chart` for the funnel chart; and to `check-analysis` before sharing.
