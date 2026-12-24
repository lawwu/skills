# Experiment design: <name>

Status: draft | agreed <date> by <who> | amended <date>
Owner of the decision: <who> · Analyst: <who> · Planned start: <date> · Planned read-out: <date>

## Decision

**Hypothesis**: because <evidence>, <change> for <population> moves <primary metric> by at least <MDE>.

| Outcome | Action |
|---|---|
| Win | <what ships, to whom> |
| Flat | <what happens; who decides whether a neutral change ships> |
| Loss | <what happens> |

## Metrics

| Role | Metric | Formula (numerator / denominator, attribution window) | Direction | Margin |
|---|---|---|---|---|
| Primary | | | | n/a |
| Guardrail | | | must not worsen | <worst acceptable change, absolute or relative> |
| Diagnostic | | | | n/a |

## Units and population

- **Randomization unit**: <unit>, because <reason>
- **Analysis unit**: <unit>. Variance when it differs from the randomization unit: <delta method | summed to the randomization unit | n/a>
- **Interference**: <none expected, because … | cluster design on … | switchback with window …>
- **Eligibility and exclusions**: <rules, applied before assignment>
- **Exposure event**: <event and the condition under which it fires in every arm>
- **Concurrent experiments on this surface**: <names, and how they are kept apart>

## Baseline

| Quantity | Value | Window | Population | Query |
|---|---|---|---|---|
| Primary metric | | <dates, whole weeks> | | `queries/<file>.sql` |
| Standard deviation per randomization unit | | | | |
| New eligible units per day | | | | |
| CUPED covariate and its correlation | <or none> | | | |

Unusual in the window: <holiday, outage, launch, or nothing>

## Size and duration

- **MDE**: <value>, <absolute | relative>, chosen because <what a smaller lift would not justify>
- **Alpha**: <0.05>, <two-sided | one-sided, because a loss and a flat result lead to the same action> · **Power**: <0.80>
- **Allocation**: <control % / treatment %>; ramp: <schedule, and that ramp days are analysed apart>
- **n per arm**: <control> / <treatment> randomization units
- **Run**: <N days = W whole weeks>, <start> to <end>; last cohort complete on <date>
- **Method**: <the script's method line>. Command: `<the sample_size.py command>`

## Decision rule

| Primary metric, 95% interval | Guardrails | Decision |
|---|---|---|
| Excludes zero, in favour | Every interval inside its margin | Ship |
| Excludes zero, in favour | Any interval crosses its margin | <do not ship | named person decides the trade> |
| Includes zero, upper bound below the MDE | any | Flat: <action>. The test ruled out a lift of the MDE |
| Includes zero and the MDE | any | Inconclusive: <rerun larger | do not ship>. No extension without a sequential plan |
| Excludes zero, against | any | Do not ship |
| Sample ratio mismatch or broken exposure | any | Rerun after the cause is fixed. No lift is reported |

- **Test and interval**: <z-test on counts | Welch on per-unit values | delta method, clustered on …>; covariate adjustment: <CUPED on … | none>
- **Multiple comparisons**: <one primary, no correction | Holm across K arms | …>; guardrails tested uncorrected
- **Pre-registered segments**: <list, at most a handful, with the correction> | none. Every other segment is exploratory
- **Novelty**: <the full period is the primary analysis | the first N days are excluded, decided now>
- **Looks**: <none before the end | method, looks, boundaries, maximum n>
- **Stop for harm**: <guardrail and threshold that ends the test early>

## Amendments

<date, what changed, why, who agreed. Empty at launch.>
