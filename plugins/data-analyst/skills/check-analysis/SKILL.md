---
name: check-analysis
description: QA an analysis, your own or a colleague's, before it reaches a stakeholder. Re-derives the headline number independently, reconciles totals to a trusted source, checks the definition, population, period and denominator, and tests the reasoning (Simpson's paradox, survivorship, cherry-picked periods, correlation presented as cause, missing uncertainty, misleading charts, conclusions the evidence does not support). Returns a verdict of ready to share, share with caveats, or do not share, with findings by severity and what was not checked. Use when someone asks to check, QA or sanity-check an analysis, a deck, a notebook or a findings document before sending it, asks whether a result is solid enough to present, is asked to peer review a colleague's analysis, or has a number that surprised them and wants to know if it is real.
argument-hint: "<analysis folder, document, notebook or pasted findings>"
---

<!-- Draws on analysis-qa and explain-methodology in nimrodfisher/data-analytics-skills
(https://github.com/nimrodfisher/data-analytics-skills, MIT, (c) 2026 Nimrod Fisher) and on
validate-data in Anthropic's knowledge-work-plugins
(https://github.com/anthropics/knowledge-work-plugins/tree/main/data, Apache-2.0). -->

# Check an Analysis

The last look before a number leaves the team. A stakeholder acts on the headline and never reads the query, so the check is aimed at the headline: is the number right, and does the conclusion follow from it. Reading an analysis and finding it plausible is not a check. Each step below ends in something measured.

## 1. Extract the claims

Read the analysis and write down:

- The **headline claims**: the one to three statements a reader will repeat, each with its number ("checkout conversion fell from 3.4% to 2.9% after the redesign").
- The decision each claim is meant to support, and who will make it.
- What you have to check them with: queries, data extracts, notebooks, charts, and whether the warehouse is bound ([systems.md](../../references/systems.md)).

For each claim, note what it carries per [reporting.md](../../references/reporting.md): definition, population, period, grain, source. A missing item is a finding of at least `medium`, because the reader will fill the gap with their own assumption.

Done when each headline claim is one sentence with its number, and each has its five items or a finding for the ones missing.

## 2. Re-derive the headline number

Write a fresh query for each headline number from the claim's definition, before reading the author's query closely. Take a different route where one exists: another table that records the same events, row-level data in place of a pre-aggregated table, or a count built up from segments. Reading the author's query and agreeing with it repeats their assumptions. An independent derivation only shares their intent.

Estimate, then run, as the warehouse binding says. Compare:

- **Match** within the team's tolerance (1% when none is set): the number is reproduced.
- **Mismatch**: find the cause before going on. It is a definition, a population, a period, or one of the traps in [traps.md](../review-sql/references/traps.md). Whichever derivation is wrong, the gap is a finding.

When checking your own work, the re-derivation matters more: the same author makes the same mistake twice. Change the route, and treat a perfect match on the first try with a query of the same shape as weak evidence.

With no way to run a query (warehouse unbound, no extract), recompute what the provided data allows, and mark every number you could not reproduce as unverified. An analysis whose headline is unverified cannot be "ready to share".

Done when each headline number is reproduced, has an explained gap, or is marked unverified.

## 3. Reconcile to a trusted source

Tie the analysis to something outside itself:

- The total behind the headline against a source of record: a finance table, the dashboard the stakeholder already watches, a trusted number recorded in the data context layer when one is bound. A stakeholder who sees 41,200 here and 43,900 on their dashboard stops reading.
- Parts against the whole: segments sum to the total, funnel steps only shrink, shares sum to 100%.
- The same metric for an earlier period against what was reported then. A restated history needs a sentence explaining why.

Done when each total matches a named source within tolerance, the gap is explained in the analysis, or "no trusted source found" is on the not-checked list.

## 4. Check definition, population, period and denominator

- **Definition**: the metric as computed matches the team's standard (read a standard in the knowledge base, when one is bound) and what the stakeholder means by the word. "Active" and "churned" are where analyses and readers part ways.
- **Population**: who is excluded by each filter and join, and whether anyone was excluded by accident. Look for survivorship: a population defined by who exists today, used to describe the past.
- **Period**: the last period is complete, both sides of a comparison have the same length and the same weekdays, and the time zone is the reporting one. Check that the window was not chosen after seeing the data: rerun the headline with the window moved or widened by one period each way.
- **Denominator**: a rate divides by the population that could have produced the numerator. Conversion over sessions and conversion over users are different numbers, and a denominator that changes between the two sides of a comparison (a new traffic source, a redefined cohort) manufactures a trend.

Send every query behind a headline number through `review-sql`. This skill does not repeat that walk.

Done when each of the four has a verdict per headline claim, and each query has been reviewed or is listed as not reviewed.

## 5. Test the reasoning

Run the check for each. A fault that reverses or removes the conclusion is a `blocker`.

- **Simpson's paradox and mix shift**: recompute the headline within each level of the two or three largest segments (platform, plan, region, new against returning). A change that appears overall and in no segment, or reverses in most, is a change in mix. Report it as mix, with both views.
- **Correlation presented as cause**: for each "because", "drove" or "led to", list what else changed at the same time, whether the groups compared chose themselves, and whether the cause could run the other way. Without an experiment or a credible comparison group, the wording is "coincided with" and a `high` finding stands until it is.
- **Missing uncertainty**: compare the size of the change with the metric's ordinary period-to-period variation over the prior eight or more periods. A sample, experiment or forecast needs an interval. A rate with fewer than about 30 events in the numerator needs its raw counts shown.
- **Selective reporting**: ask how many segments, metrics and periods were examined to find the one reported. One striking segment out of twenty is expected by chance.
- **Regression to the mean**: a group selected for an extreme value (worst stores, top spenders) moves toward the average next period with no intervention.
- **Baseline**: the comparison period is a fair one. Check last year and the trailing average as well as last period, for seasonality and for a baseline that was itself unusual.

Done when each of the six has a result for each headline claim: clear with the evidence, a finding, or does not apply.

## 6. Check the charts

For each chart a stakeholder will see:

- A bar or area axis starts at zero. A line chart may start elsewhere when the axis is labelled and the range does not turn noise into a cliff.
- Two series share an axis, or the dual axes are scaled so the visual relationship is not an artefact of the scaling.
- Panels being compared share a scale. Time intervals are even.
- The last point is a complete period. A partial one draws a drop that is not there.
- A cumulative chart is not hiding a falling rate, and a percentage is not hiding a tiny base.
- The title states what the chart shows, and the chart shows it. Read the title, look for three seconds, and say what a hurried reader concludes.

Done when each chart is marked clear or has a finding with the change to make.

## 7. Does the conclusion follow

Set each conclusion and recommendation beside the evidence for it. Check that it claims no more than the evidence: the right population (a result for trial users stated for all users), the right strength (a 0.3 point move within noise called a decline), and the limitations placed where the reader will meet them, beside the claim. Name the most plausible alternative explanation and whether the analysis rules it out. Ask what result would have changed the decision. If none would, say so.

Done when every conclusion is marked supported, overstated or unsupported.

## 8. Verdict

Use the severity levels in [reporting.md](../../references/reporting.md).

- **Do not share**: any `blocker`, or a headline number that failed re-derivation.
- **Share with caveats**: no blocker, and each `high` finding is either fixed or can be stated as a caveat that leaves the decision standing. Write the caveats in the words the stakeholder should read.
- **Ready to share**: every headline number reproduced and reconciled, and nothing above `medium` open.

Report in this order: the verdict in one line; each headline claim with reproduced, gap or unverified; findings as a table (severity, claim affected, evidence, fix), most severe first; the caveats to add; the checks that passed; and what was **not checked**. For a colleague's work, write findings about the analysis and give the fix with each, so the author can act on the list without a meeting.

When a review surface is bound, offer to publish the analysis with this report and request review. Publishing is a `needs-approval` action: say where it would go and who would see it, and wait. Record the sign-off there when it comes. When the analysis passes and needs writing up for its audience, hand it to `tell-data-story`.
