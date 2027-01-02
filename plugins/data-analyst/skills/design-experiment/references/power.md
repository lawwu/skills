# Power, sample size and duration

What `scripts/sample_size.py` computes, and what to feed it.

## Formulas

Notation: `p1` baseline rate, `p2 = p1 + d`, `q = 1 - p`, `d` the absolute MDE, `r = n_treatment / n_control`, `z_a = z(1 - alpha/2)` two-sided or `z(1 - alpha)` one-sided, `z_b = z(power)`.

**Proportion** (two-proportion z-test, variance pooled under the null):

```
pbar = (p1 + r*p2) / (1 + r)
n_control = [ z_a*sqrt(pbar*qbar*(1 + 1/r)) + z_b*sqrt(p1*q1 + p2*q2/r) ]^2 / d^2
```

This matches the pooled z-test that `analyze-ab-test` runs on counts. Baseline 10%, `d` = 2 points, alpha 0.05 two-sided, power 0.80 gives 3,841 per arm. Two common shortcuts differ: the unpooled form `(z_a + z_b)^2 (p1*q1 + p2*q2) / d^2` gives 3,839, and `2 (z_a + z_b)^2 p1*q1 / d^2`, which ignores the treatment arm's variance, gives 3,532 and is 8% short here. The gap grows with the relative size of the effect.

A decrease needs fewer units than an increase of the same absolute size when `p1 < 0.5`, because the variance falls. The inverse mode reports both directions.

**Mean** (two-sample z-test, one standard deviation for both arms):

```
n_control = (z_a + z_b)^2 * sd^2 * (1 + 1/r) / d^2
```

`sd` is the standard deviation of the metric across randomization units over the test window. Under about 30 per arm the script warns: use a t-based calculation.

**Power at a given n and effect**: `Phi((|d| - z_a*SE0) / SE1)`, with `SE0` the null and `SE1` the alternative standard error. The far tail is ignored. **Detectable effect at a given n**: the `d` that makes that power equal the target, solved numerically for proportions.

Every n is multiplied by `design_effect * (1 - cuped_rho^2)`, and in the inverse modes n is divided by it.

## Ratio and clustered metrics: plan in randomization units

When the metric's denominator is finer than the randomization unit (conversion per session, revenue per order, click-through rate, all under user randomization), a per-row variance is too small. Plan with the linearized standard deviation:

1. Per randomization unit `i`, sum the numerator `y_i` and the denominator `d_i` over the baseline window.
2. `R = sum(y) / sum(d)`, `dbar = mean(d)`.
3. `sd_lin = stddev(y_i - R*d_i) / dbar`.

Then run `--metric mean --baseline R --sd sd_lin`. The n it returns counts randomization units. This is the same delta-method variance `analyze-ab-test` uses, so the plan and the analysis agree.

## Design effect

Use `--icc` and `--cluster-size` when the randomization unit is a group (a store, an account, a region) and only an intracluster correlation is known:

```
design_effect = 1 + ((1 + cv^2)*m - 1) * icc
```

`m` is the mean number of analysis units per cluster and `cv` the coefficient of variation of cluster size (`--cluster-size-cv`, default 0). Unequal clusters cost more than the equal-size formula says. An ICC of 0.02 with 50 units per cluster already doubles the sample. When baseline data exists, prefer the linearized standard deviation above with clusters as the unit; it needs no ICC.

With fewer than about 30 clusters per arm the normal approximation is optimistic. Size by simulation on historical cluster totals, and plan a permutation test.

## CUPED

Adjusting the metric by a pre-experiment covariate `X` (usually the same metric in the weeks before assignment) multiplies the variance by `1 - rho^2`, where `rho = corr(Y, X)` across randomization units. Pass `--cuped-rho`.

- Measure `rho` on the eligible population over windows shaped like the test: `X` from the pre-period, `Y` from a period as long as the planned run.
- Units with no history (new users) get no reduction. Compute `rho` on the whole eligible population with missing `X` filled the way the analysis will fill it, so the number already reflects coverage.
- `X` is fixed before assignment. A covariate measured after exposure can be moved by the treatment and biases the estimate.
- `rho` = 0.5 saves 25% of the sample; 0.7 saves 49%. Check the claim against data before promising a shorter test.

The design names the covariate and its window. How the adjusted metric is computed and tested is in [intervals.md](../../analyze-ab-test/references/intervals.md).

## Allocation, arms and sidedness

- **Unequal allocation**: `--ratio` is `n_treatment / n_control`. For a fixed total, 50/50 minimises the variance of the difference; a 90/10 split needs 2.8 times the total sample of 50/50 for a mean metric.
- **Several treatment arms**: `--treatment-arms K` scales the total and the duration. Add `--comparisons K` when any arm beating control triggers a ship, which tests each at `alpha / K`. Bonferroni is slightly conservative next to Holm or Dunnett, and correct to plan with.
- **One-sided**: `--sides 1`. Valid only when the design commits, before launch, to treating a loss exactly like a flat result.
- **Guardrail as non-inferiority**: to show a guardrail is not worse than a margin, size it approximately with `--sides 1` and the margin as the MDE. The guardrail passes when the lower bound of its interval is above the negative margin.

## Duration

`--daily-traffic` is new eligible randomization units per day across all arms; `--traffic-share` is the fraction of them in the experiment. The script divides total n by units per day and rounds up to whole weeks.

- Units accumulate sub-linearly. Take the daily figure from distinct first exposures over a past window as long as the planned run, and recompute if the run length changes.
- The baseline rate and standard deviation move with the window. After the first duration estimate, re-measure them over that many weeks and rerun once.
- Past about eight weeks, identity churn (cleared cookies, new devices) breaks user-level assignment and seasonality enters. The script notes it. Reduce variance or change the design.
- A metric with a delayed outcome (a 14-day conversion, a 30-day retention) needs the run plus the attribution window before the last cohort is complete. Put the read-out date in the design.

## Check a result

The script's method was checked against `statsmodels.stats.proportion.power_proportions_2indep` (power 0.8000 at 3,841 per arm) and by simulation of the pooled z-test (0.801 at 3,841; type I error 0.050). Rerun the worked case in the script's header after any edit.
