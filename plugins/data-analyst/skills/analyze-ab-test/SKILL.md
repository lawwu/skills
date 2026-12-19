---
name: analyze-ab-test
description: Analyze a finished or running A/B test against its written design and reach a decision. Checks sample ratio mismatch before anything else and stops the lift analysis when it fails, checks exposure and assignment integrity, then reports the primary metric as an absolute and a relative lift with confidence intervals and the method named, the guardrails, practical against statistical significance, the effect of peeking, multiple metrics and segments, and novelty by day. Ends in ship, do not ship, extend or rerun, tied to the pre-registered rule. Use when a test has ended and needs a call, someone asks whether a lift is significant or real, a test result is disputed or looks too good, a test came back flat and someone asks what that rules out, someone wants to look at a test that is still running, or a win shows up only in one segment.
argument-hint: "<the experiment, and where its data and design are>"
---

<!-- Adapted from ab-test-analysis in Nimrod Fisher's data-analytics-skills
(https://github.com/nimrodfisher/data-analytics-skills, MIT, © 2026 Nimrod Fisher) and from
statistical-analysis in Anthropic's knowledge-work-plugins data plugin
(https://github.com/anthropics/knowledge-work-plugins/tree/main/data, Apache-2.0).
Rewritten; the analysis script is new. -->

# Analyze an A/B test

Turn experiment data into a decision the design already described. The order is fixed: design, sample ratio, integrity, primary metric, guardrails, then everything exploratory. Each step can end the analysis, and a later step never rescues an earlier failure.

Numbers follow [reporting.md](../../references/reporting.md), and findings use its severity levels. With the warehouse unbound, work from the counts or the file the person gives and say which checks could not be run.

## 1. Find the design

Look for the **design** `design-experiment` wrote: `design.md` in the analysis folder, then a search of the knowledge base when one is bound, then ask. From it take the primary metric, guardrails and margins, randomization and analysis units, exposure event, planned split, planned n and end date, MDE, test and interval method, pre-registered segments, and the plan for looks.

With no design, say so at the top of the answer as a `high` finding. Before opening any result, ask the person to name the primary metric, the MDE and the planned end, and record that these were fixed after the test ran. Everything else is exploratory.

A test still running gets steps 2 and 3 and the guardrails' stop-for-harm rule. Report the primary metric only when the design planned this look, at the boundary it set ([sequential-testing.md](../design-experiment/references/sequential-testing.md)).

Done when each of those fields has a value from the design or is listed as never pre-registered.

## 2. Test the sample ratio first

Pull one row per randomization unit: arm as assigned, first exposure time, and the numerator and denominator of each metric. Analyse units by the arm they were assigned to, whatever they received. Hand the extract to `review-sql`: a fan-out join here changes every number after it.

```bash
uv run "${CLAUDE_SKILL_DIR}/scripts/ab_test.py" --control-n 50210 --control-x 5012 \
  --treatment-n 49874 --treatment-x 5236 --planned-split 0.5 --json analyses/<date>-<slug>/data/primary.json
```

The script runs a chi-square test of units per arm against the planned split and marks the result untrustworthy when p < 0.001. Run it on assigned units and again on exposed units. A **sample ratio mismatch** means the arms are no longer comparable populations, and no adjustment to the lift repairs that.

On a mismatch, stop the lift analysis. Report it as a `blocker`, give the counts, localise it by day, platform and exposure step, and name the likely cause from [references/validity.md](references/validity.md). The decision is rerun. Quote no lift, including the one the script prints under its warning.

Done when the test has passed on both assigned and exposed units, or the analysis has stopped with the mismatch reported.

## 3. Check exposure and assignment

- Every unit appears in one arm. The script fails on a `--cluster-col` id found in both.
- The exposure event fires at the same rate and on the same condition in each arm, and exposure precedes every outcome counted.
- The run matches the design: start and end dates, whole weeks, the allocation held constant (ramp days analysed apart), the attribution window complete for the last cohort.
- Exclusions were applied to all arms by the same rule, and none was added after results were visible.
- Outcomes are logged by the same code path in each arm. A lift far beyond what the design expected is more often an instrumentation difference than a discovery: check logging before believing it.

Done when each line is confirmed with a query or listed under what was not checked.

## 4. Estimate the primary metric

Report each arm's value, the absolute lift and the relative lift, each with a 95% interval and the method named, and the p-value from the test the design named.

- Units randomized and counted one-to-one, binary outcome: counts input, as above.
- A mean per unit (revenue per user): `--csv <file> --arm-col arm --value-col value`.
- An analysis unit finer than the randomization unit, or a ratio metric: add `--cluster-col <unit id>` and, for a ratio, `--denominator-col`. A per-row test here understates the variance and overstates significance.
- Heavy tails: add `--bootstrap 2000`.
- Under 30 randomization units per arm, a CUPED or capped metric, a one-sided design, or a reader who asks for the formula: read [references/intervals.md](references/intervals.md).

Take the relative lift's interval from the script. Dividing the absolute interval by the control value ignores the control's own uncertainty and is too narrow.

Done when the primary metric has both lifts, both intervals, the method line from the script and the command that produced them.

## 5. Read it against the design

Compare the interval with zero and with the pre-registered MDE:

| Interval for the lift | Reading |
|---|---|
| Entirely beyond the MDE, in favour | A win of practical size |
| Excludes zero, includes values below the MDE | Real, and possibly too small to matter. Say both |
| Includes zero, upper bound below the MDE | Flat. The test rules out a lift as large as the MDE |
| Includes zero and the MDE | Inconclusive. The test could not tell a useful lift from none |
| Excludes zero, against | A loss |

A result that is not significant is reported as what it rules out: the interval's two bounds, and the script's smallest effect detectable at 80% power. "No effect" is a claim the data rarely supports. A significant result from a test much smaller than planned overstates the true effect on average; say so when n fell short.

Run each guardrail through the same script and compare its interval with its margin. A guardrail whose interval crosses the margin has not been shown safe, whatever its p-value.

Done when the primary metric has one of the five readings and each guardrail is inside its margin, across it, or beyond it.

## 6. Check what could bend the reading

Read [references/validity.md](references/validity.md) for the procedure behind each:

- **Peeking**: was the test stopped or extended on its results? If the design had no sequential plan, the nominal interval is too narrow. State it and downgrade the reading.
- **Multiple metrics and arms**: apply the correction the design named. With none named, report how many comparisons were looked at and apply Holm across those that could have triggered a ship.
- **Segments**: pre-registered segments are tested with their correction. Every other segment is exploratory, labelled so, and feeds the next design. A lift in one segment and not another is a claim about their difference: test the interaction.
- **Novelty**: plot the lift by day since first exposure, with intervals (`build-chart`). A lift that decays toward zero is not the long-run effect.

Done when each of the four has a finding or a line saying it does not apply and why.

## 7. Decide

Apply the design's decision rule as written and name the row that applied:

- **Ship**: the primary reading and every guardrail meet the rule.
- **Do not ship**: a loss, a guardrail across its margin, or a flat result where the design says flat does not ship.
- **Extend**: only where the design planned it, or the planned n was never reached for a reason unrelated to the result.
- **Rerun**: a sample ratio mismatch, broken exposure, or an inconclusive result. Hand the next design to `design-experiment` with the observed variance.

When the person wants a decision the rule does not give, report the rule's answer and the departure as separate things. Write `findings.md` in the analysis folder with the numbers, the checks that passed and what was not checked. Run `check-analysis` before sharing, use `tell-data-story` for the write-up, and record the decision in the knowledge base when one is bound.

Done when the answer states one of the four decisions, the rule it came from, and every departure from the design.
