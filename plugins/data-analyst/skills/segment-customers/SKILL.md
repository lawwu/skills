---
name: segment-customers
description: "Split customers into a few groups a team will treat differently: start from the decision, try rules and RFM before clustering, profile each segment against the overall average, name segments by behaviour, map each to an action, and say when the groups are not distinct enough to use. Use when someone asks who the best or most at-risk customers are, wants target groups for a campaign, pricing or onboarding, wants personas from behavioural data, or asks whether an existing segmentation still holds."
argument-hint: "<decision the segments serve> [customer table]"
---

<!-- Draws on segmentation-analysis in nimrodfisher/data-analytics-skills
(https://github.com/nimrodfisher/data-analytics-skills, MIT, (c) 2026 Nimrod Fisher) for
decision-first segmentation, RFM and profiling against the average. Survivorship and
multiple-comparison cautions follow the statistical-analysis skill in
anthropics/knowledge-work-plugins (https://github.com/anthropics/knowledge-work-plugins/tree/main/data,
Apache-2.0, Anthropic). -->

# Segment Customers

A segmentation earns its place when each segment gets a different treatment. Work from the decision to the groups, and use the simplest method that separates them.

## 1. Start from the decision

Ask what will be done differently per segment, by whom, and through which system (a campaign tool, a sales queue, a pricing page). That answer sets:

- **The unit**: customer, account, household or user.
- **How many segments**: the number of distinct treatments the team can run, usually three to six.
- **Which variables are allowed**: ones the acting system can see at the moment it acts. A segment defined on a survey answer cannot be targeted in an email tool that lacks it.
- **How a new customer gets assigned**: the rule has to run on tomorrow's customers too.

When the ask is to predict an individual outcome (who will churn, who will buy, a score per customer), that is a model. Hand off to `select-approach` in the agentic-ml plugin.

Done when you can write "segment A gets X, segment B gets Y" as a template, even with the segments still unknown.

## 2. Build one row per customer as of a date

Pick an **as-of date** and compute every feature from a window ending on it: recency, frequency, spend, tenure, product breadth, channel. Keep the outcome the segments will be judged on (next-quarter revenue, churn after the as-of date) out of the features and measure it after the as-of date. Segments built on an outcome and then shown to "predict" it are circular.

State the population: all customers ever, or customers active in the window. Leaving out lapsed customers removes the segment a win-back decision needs.

Done when the table has one row per unit, a stated as-of date and window, and row count equal to the population count.

## 3. Choose the method, simplest first

1. **Rules**: thresholds on one to three variables the business already uses (plan, tenure, spend band). Transparent, stable, assignable by anyone. Try this first and stop here when it separates the outcome.
2. **RFM**: recency, frequency and monetary value, each scored and combined into named groups. The default for a transactional business. Read [references/rfm.md](references/rfm.md) before scoring: tied frequencies and drifting quantiles are where it goes wrong.
3. **Clustering**: when the useful groups are unknown and several behaviours matter together. Read [references/clustering.md](references/clustering.md) before running it. Its requirements: transform and scale the features, choose k by a criterion stated beforehand, and show the segments are stable across seeds and resamples.

Move down the list only when the method above fails step 5, and say in the answer that it was tried.

Done when a method is chosen with the reason the simpler one was not enough.

## 4. Profile each segment against the overall average

For every segment report its size (count and share of customers), share of revenue, and each feature's median beside the overall median, as an **index** (segment over overall × 100) or a difference in the feature's own units. Use medians for spend and frequency; a few large accounts carry a mean.

**Name each segment by what its customers do**: "lapsed high spenders", "weekly small baskets". A name such as "Cluster 3" carries nothing, and a name such as "Champions" hides the rule. Put the defining rule beside the name.

Done when every segment has a size, a profile table and a behavioural name with its rule.

## 5. Test whether the segments are usable

Run each check and report the result, including the failures:

- **Distinct**: the segments differ on the outcome held out in step 2 by more than its spread within segments. Show the outcome's distribution per segment, since medians can differ while distributions overlap almost entirely.
- **Sized to act on**: no segment so small the treatment is not worth building, and none holding nearly everyone. Segments under about 30 customers are reported with counts.
- **Stable over time**: rebuild as of a date one period earlier and count how many customers change segment. Heavy migration between adjacent segments means the boundaries sit in dense regions of a continuum.
- **Assignable**: a plain rule, or a short decision tree fitted to the segment labels, reproduces the assignment well enough for the acting system to apply it.
- **Different in treatment**: the template from step 1 fills in with a different action per segment. Two segments that get the same action are one segment.

When the checks fail, say so: the customers form a continuum on these variables, and a score with one or two cut points, set by the capacity of the team acting on it, serves the decision better than named groups.

Done when each of the five checks has a result and the conclusion follows from them.

## 6. Answer

Lead with the segments, their sizes and the action each maps to. Then, following [reporting.md](../../references/reporting.md):

- The decision, unit, population, as-of date and feature window.
- The method, and the simpler ones tried.
- One profile per segment: name, rule, size, revenue share, index table, held-out outcome.
- The usability checks, passed and failed.
- What was not checked. Whether the treatment works for a segment is unknown until it is tested.

A profile describes who is in a segment. It does not show the segment will respond to its treatment: hand off to `design-experiment` to test a treatment within a segment. Save the assignment query in the analysis folder so the segments can be rebuilt on a later date. Writing segment labels back to a customer table is a change to data: say what would be written and wait for approval.

Hand off to `build-chart` for the profile charts and to `check-analysis` before sharing.
