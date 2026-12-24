---
name: design-experiment
description: Design an A/B test before launch and write the design down so the analysis cannot be bent afterwards. Fixes the hypothesis and the decision each outcome leads to, one primary metric, guardrails, the randomization unit, eligibility and exposure, a baseline measured from real data, the minimum detectable effect, sample size and duration, the decision rule, the multiple-comparisons plan and whether anyone may look early. Use when someone is planning an experiment, asks how many users or how long a test needs, asks what lift a fixed window can detect, wants a test plan checked before launch, wants to stop a test early or look at it while it runs, or asks whether a change can be A/B tested at all (users affect each other, too little traffic).
argument-hint: "<the change to test and the metric it should move>"
---

<!-- Adapted from experiment-design in Nimrod Fisher's data-analytics-skills
(https://github.com/nimrodfisher/data-analytics-skills, MIT, © 2026 Nimrod Fisher) and from
statistical-analysis in Anthropic's knowledge-work-plugins data plugin
(https://github.com/anthropics/knowledge-work-plugins/tree/main/data, Apache-2.0).
Rewritten; the sample size script is new. -->

# Design an experiment

Produce a **design**: a short record, agreed before launch, that fixes every choice the analysis would otherwise make after seeing the data. A choice left open is a choice made later in the direction of the result.

Every number in the design follows [reporting.md](../../references/reporting.md). The design is a draft until the baseline queries have run; with the warehouse unbound, write the queries and mark each number that depends on them unverified.

## 1. Tie the test to a decision

Write the hypothesis as: because of this evidence, this change, for this population, moves this metric by at least this much. Then write what the team does on a win, on a flat result and on a loss. When all three lead to the same action, say that the test cannot change the decision and stop here.

Search the knowledge base, when one is bound, for earlier tests on this surface and for experiments that will run on it at the same time.

Done when each of the three outcomes names a different action, or the person has been told the test decides nothing.

## 2. Choose the metrics

- **Primary metric**: exactly one. It decides. Read its definition as a standard in the knowledge base when one is bound; otherwise write numerator, denominator and attribution window. Clicks on the new element measure whether the change was noticed, so they are a diagnostic.
- **Guardrails**: the few metrics that veto a ship (revenue per user, refunds, latency, unsubscribes), each with the worst change the team will accept. That margin is a number, written now.
- **Diagnostics**: anything else. They explain a result and decide nothing.

Done when the primary metric and every guardrail has a formula, a direction and, for guardrails, a margin.

## 3. Choose the unit, eligibility and exposure

- **Randomization unit**: the unit that receives one consistent experience, a user or account by default. Give the reason.
- **Analysis unit**: the denominator of the primary metric. When it is finer than the randomization unit (sessions, orders or page views under user randomization), rows from one user are correlated, and the design says the analysis uses the delta method or sums to the randomization unit first.
- **Interference**: when one unit's treatment changes another unit's outcome (a marketplace with shared supply, a social graph, a shared budget, a ranking that reorders against control), unit-level randomization is biased, usually upward. Read [references/interference.md](references/interference.md) to choose a cluster or switchback design.
- **Eligibility**: who can be assigned, and every exclusion (employees, bots, units in a conflicting test), applied identically to all arms before assignment.
- **Exposure**: the logged event that says a unit could have seen a difference. It fires on the same condition in every arm, and the condition cannot depend on the treatment. An exposure the treatment can cause or prevent produces a sample ratio mismatch and an invalid test.

Done when the design names the randomization unit, the analysis unit, how variance is handled when they differ, and an exposure event that fires in the control arm.

## 4. Measure the baseline from real data

Query the eligible, exposed population as step 3 defines it. Hand the query to `write-sql` and `review-sql` when it is more than a single aggregate.

- Use a window as long as the planned test, in whole weeks. A per-user rate or mean accumulates over the window, so a 7-day baseline does not describe a 28-day test.
- Compute the metric and its standard deviation per randomization unit. For a ratio or clustered metric use the linearized standard deviation in [references/power.md](references/power.md).
- Count new eligible units entering per day: distinct units first exposed in the window, divided by its days. Daily actives times days counts returning users again and overstates the sample.
- Note anything unusual in the window (a holiday, an outage, a launch) and whether the test period will resemble it.

Done when the baseline, its standard deviation and new units per day each carry a query, a window and the population they describe.

## 5. Set the effect, then the size and duration

Choose the **minimum detectable effect** (MDE) from the decision in step 1: the smallest lift that would change what the team does, given what the change costs to build and keep. State it as absolute or relative and never leave that to the reader. A relative 5% on a 10% rate is 0.5 points.

```bash
uv run "${CLAUDE_SKILL_DIR}/scripts/sample_size.py" --metric proportion --baseline 0.10 --mde-rel 0.05 \
  --daily-traffic 4000 --json analyses/<date>-<slug>/data/sample_size.json
```

`--metric mean --sd` sizes a continuous metric; `--n-control` or `--days` returns the effect detectable at a fixed size; an MDE with an n returns power. `--ratio`, `--treatment-arms`, `--sides`, `--comparisons`, `--design-effect` (or `--icc` with `--cluster-size`) and `--cuped-rho` cover unequal allocation, several arms, one-sided tests, Bonferroni, clustering and CUPED. The method is a fixed-horizon normal approximation; [references/power.md](references/power.md) gives the formulas and says when each option is valid.

- Run whole weeks, two at minimum when returning users will see the change, so the weekly cycle is balanced and a novelty or primacy effect has time to show.
- Allocate equally unless risk argues otherwise; an unequal split costs power. Data from a ramp at a different split is analysed apart from the main period.
- When the size the MDE needs is out of reach, change the design (a tighter exposure, CUPED, a larger change, a metric closer to the change) or report that the test is infeasible. Raising the MDE to fit the traffic produces a test that cannot answer the question.

Done when the design states n per arm, the run length in whole weeks, the allocation, and the script's method line and inputs.

## 6. Fix the decision rule

Write, before launch:

- The rule for ship, do not ship and rerun, in terms of the primary metric's interval against zero and the MDE and each guardrail's interval against its margin. Include the flat result: an interval that excludes the MDE ends the question, and the design says what happens then.
- The test: two-sided at 0.05 unless a loss and a flat result lead to the same action, the interval method, and any covariate adjustment.
- **Multiple comparisons**: one primary metric needs no correction. Several treatment arms, or several metrics that can each trigger a ship, are corrected (Holm or Bonferroni), and the sample size uses the corrected alpha. Guardrails are tested uncorrected, because the costly error there is a missed harm. Segments are listed now or reported later as exploratory.
- **Peeking**: either nobody acts on the primary metric before the planned end, or the design names a sequential method and its looks. Read [references/sequential-testing.md](references/sequential-testing.md) before agreeing to any early look. Stopping early for harm on a guardrail is always allowed.

Done when a reader could apply the rule to any result without asking a question.

## 7. Write and record the design

Fill [assets/experiment-design.md](assets/experiment-design.md) and save it as `design.md` in the analysis folder. Show it to the person who asked and to whoever owns the decision. Once they agree, record a decision in the knowledge base when one is bound, so `analyze-ab-test` finds it. A change after launch is a dated amendment with its reason, never an edit.

Done when every field of the template is filled or marked open with an owner, and the design sits where the analysis will look for it.
