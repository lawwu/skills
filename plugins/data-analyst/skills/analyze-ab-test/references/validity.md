# What breaks an A/B result

Procedures for the checks in steps 2, 3 and 6.

## Sample ratio mismatch

The test: chi-square goodness of fit with 1 degree of freedom on randomization units per arm against the planned split. The line is p < 0.001, strict because the check is repeated daily and across cuts; 50,000 vs 51,000 on a 50/50 plan gives chi-square 9.90, p = 0.0017, which is suspicious and not yet a mismatch. Count randomization units, never rows or sessions.

A mismatch says units are missing from one arm for a reason related to the arm. The missing units are not a random sample, so the remaining arms differ in more than the treatment, and the lift is biased by an unknown amount in an unknown direction. A tiny imbalance can carry a large bias: the units that drop are often the most or least engaged.

Localise it before guessing:

1. Run the test on assigned units, then on exposed units. A mismatch only among exposed units means the exposure event depends on the treatment.
2. Run it by day. A mismatch that starts on one date points at a deploy or a ramp change.
3. Run it by platform, browser, app version, country and new against returning units. A mismatch in one cell points at that client.

| Cause | Signature |
|---|---|
| Exposure logged at a point the treatment changes (a faster page logs more, a crash logs less) | Assigned units balanced, exposed units not |
| Redirect or extra load in one arm, with drop-off before logging | Fewer units in the redirected arm, worst on slow clients |
| Bot or fraud filtering that keys on behaviour the treatment changes | Mismatch appears after filtering |
| Assignment not sticky (re-randomized on return, cleared identifiers) | Units present in both arms |
| A ramp analysed as one period, or arms started at different times | Mismatch by day, aligned with the ramp |
| A filter or join in the analysis query that touches arms unequally | Raw assignment table balanced, analysis table not |
| Eligibility evaluated after assignment | Mismatch concentrated in the excluded group |

Restricting the analysis to the cells without a mismatch is a post hoc choice. Report it as exploratory and rerun the test.

## Exposure and trigger integrity

- **Triggered analysis** keeps only units for which the arms could differ. It is valid when the trigger condition is evaluated identically in every arm, which usually means logging in control the moment the treatment would have shown. A trigger defined by a treatment-only event (saw the new banner) has no control counterpart and compares a selected group with everyone.
- A triggered lift applies to triggered units. For the effect on the whole population, multiply the absolute effect per triggered unit by the triggered share, or analyse all assigned units.
- Units are analysed in the arm they were assigned to. Dropping treatment units that never engaged with the change, or moving them to control, breaks the randomization.
- Outcomes before first exposure are not outcomes of the treatment. Count from exposure.

## Peeking and early stopping

Find out how the stopping time was chosen: the planned date, a scheduled look, or someone watching a dashboard. [sequential-testing.md](../../design-experiment/references/sequential-testing.md) gives the size of the error and what to report in each case. A dashboard that showed a p-value daily to people able to stop the test counts as peeking even when the test ran to its planned end, if stopping was on the table.

## Multiple metrics, arms and segments

Count the family: every comparison that, had it come out significant, would have been reported as a win.

- **Holm** (controls the chance of any false win): sort the m p-values ascending. Compare the smallest with alpha/m, the next with alpha/(m-1), and so on. Stop at the first that fails; it and all larger ones are not significant.
- **Benjamini-Hochberg** (controls the false discovery rate, for a long list of secondary metrics): sort ascending and find the largest i with p_i <= i*q/m. The first i are discoveries.
- The primary metric, alone and pre-registered, is tested at the full alpha. Guardrails are read against their margins uncorrected: correcting them makes harm easier to miss.

Segments:

- A segment is defined by something fixed before assignment (country, platform, tenure at assignment). A segment defined by behaviour during the test (users who clicked, heavy users this month) is selected by the treatment and its comparison is not randomized.
- "Significant in segment A and not in B" is not evidence that A and B differ. Test the interaction: the difference between the two segment lifts, with its own interval (the variances add).
- With 20 exploratory segments at 0.05, one false win is expected when nothing is true. Report how many were examined.
- The overall result stands when no pre-registered segment differs. A segment win found after the fact is a hypothesis for the next design.

## Novelty and primacy

A **novelty** effect is a lift that fades as users get used to a change; a **primacy** effect is a dip that recovers as they learn it.

- Plot the lift per day or per week, each period on its own with its interval. A cumulative curve always flattens and its early swings are noise settling, so it can look like a novelty effect when none exists.
- Index by days since each unit's first exposure where the data allows, so a user's first day in week 3 is not mixed with another user's twentieth.
- Compare new units with returning ones. New units have no habit to disturb, so a lift present for returning units and absent for new ones suggests novelty.
- Daily intervals are wide. Claim a trend only when a fitted slope's interval excludes zero or the first and last week's lifts differ by more than their combined uncertainty.
- When the lift is still falling at the end, the full-period estimate overstates the long-run effect. Report the last week's lift beside it and recommend a holdback after launch.

## Results that look too good

A lift several times larger than the design's MDE, or larger than any earlier test on the surface, is more often a logging difference, a mismatch not yet found, or a metric counting something new in one arm. Recheck step 3 on the specific events behind the metric before reporting it.
