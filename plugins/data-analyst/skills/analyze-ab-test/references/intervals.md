# Tests and intervals

Which method `scripts/ab_test.py` uses for which data, the formulas, and what to do when the data falls outside them.

## Pick the method by the shape of the data

| Data | Input | p-value | Absolute lift interval | Relative lift interval |
|---|---|---|---|---|
| Binary outcome, one per randomization unit | counts | Two-proportion z-test, pooled variance | Wald, unpooled variance | Delta method on the log ratio (Katz) |
| Numeric value, one row per randomization unit | `--csv` | Welch t-test | Welch | Delta method on the log ratio |
| Rows finer than the randomization unit | `--csv --cluster-col` | Welch t on linearized unit values | Delta method, summed to the unit | Delta method on the log ratio |
| Ratio metric (numerator / denominator per unit) | `--csv --denominator-col`, with `--cluster-col` when rows are finer | same | same | same |
| Heavy tails or few units | add `--bootstrap 2000` | as above | Percentile bootstrap over units | Percentile bootstrap over units |

Intervals are two-sided at `--confidence` (default 0.95). `--alternative greater` or `less` changes the p-value only, for a design that pre-registered a one-sided test.

## Formulas

Notation: arm estimates `R_c`, `R_t`, their variances `V_c`, `V_t`, and `q` the normal or t quantile.

**Counts.** `p = x / n`, `V = p(1 - p) / n`.

- Test: `z = (p_t - p_c) / sqrt(pbar(1 - pbar)(1/n_c + 1/n_t))`, `pbar` the pooled rate. This equals the chi-square test without continuity correction.
- Absolute: `(p_t - p_c) ± q * sqrt(V_c + V_t)`.
- The test pools and the interval does not, so at the margin they can disagree. Report both as computed, and let the design's named test decide.

**Per-unit values, ratio metrics and clusters (delta method).** For each randomization unit `i` in an arm, `y_i` is the summed numerator and `d_i` the summed denominator (the row count when there is no denominator column). With `k` units:

```
R = sum(y) / sum(d)
V = var(y_i - R*d_i, ddof=1) / (k * mean(d)^2)
```

With one row per unit and no denominator, `d_i = 1`, `R` is the mean and `V = s^2 / k`: Welch's t-test exactly. With clusters, it matches the cluster-robust (sandwich) variance of a regression of the outcome on the arm, up to a finite-sample factor. The quantile is Student t with Welch-Satterthwaite degrees of freedom from the two arms' unit counts.

Why it matters: on simulated session-level conversion under user randomization (4 sessions per user on average, users differing in their rate), the per-row Wald interval covered the truth 91% of the time and the delta-method interval 95%. The gap widens as activity per unit becomes more skewed.

**Relative lift.** `L = R_t / R_c - 1`. On the log scale:

```
log(R_t / R_c) ± q * sqrt(V_t / R_t^2 + V_c / R_c^2)
```

exponentiated, minus 1. For proportions this is the Katz interval for a risk ratio. It needs both estimates positive; simulated coverage at 10% vs 11% with 5,000 per arm was 94.9%.

- Dividing the absolute interval by `R_c` treats the control value as known. On 1,000 of 10,000 vs 1,100 of 10,000 that gives +1.50% to +18.50%; the correct interval is +1.44% to +19.28%.
- When the control estimate is near zero or can be negative (a net revenue metric, a difference metric), the ratio is unstable. The script reports the point estimate with no interval. Use `--bootstrap`, or Fieller's interval, or report the absolute lift only.

**Detectable effect.** `(q + z_0.80) * SE` of the absolute lift, from the observed standard error. It describes the test's sensitivity. It is not "observed power", which is a restatement of the p-value and adds nothing.

## Bootstrap

`--bootstrap B` resamples randomization units with replacement within each arm and reports percentile intervals for both lifts. Use at least 2,000 replicates; the script refuses fewer than 1,000.

- Resample the unit that was randomized. Resampling rows inside clusters reproduces the too-narrow interval.
- It helps with skew. It does not help with few clusters: under about 30 units per arm, prefer a permutation test on unit totals, and report the count of units.
- When the bootstrap and the delta-method interval disagree materially, the sampling distribution is not yet normal. Report the bootstrap and say why.

## Heavy-tailed metrics

Revenue per user is often dominated by a few units.

- A **capped** (winsorized) metric is valid when the cap is a fixed value named in the design or computed from both arms pooled, and applied identically to every arm. A cap chosen per arm, or after seeing which arm holds the outliers, biases the comparison.
- Report the uncapped result beside it.
- A rank test (Mann-Whitney) answers whether one arm tends to have larger values, which is a different question from whether the mean, and so the total, moved. Use it only when the design named it.

## CUPED

To use a pre-experiment covariate `X` (one value per randomization unit, measured entirely before assignment):

1. `theta = cov(Y, X) / var(X)`, computed on both arms pooled.
2. `Y_adj = Y - theta * (X - mean(X))`, with `mean(X)` over both arms pooled.
3. Run the script on `Y_adj` as the value column.

The lift estimate stays unbiased because `X` cannot depend on the arm, and the variance falls by `1 - corr(Y, X)^2`. Fill a missing `X` with the pooled mean (or add an indicator for missing), the same way in both arms. Report the unadjusted result beside the adjusted one; a large gap between them means the arms differed before the test, which is worth its own look. Planning with CUPED is in [power.md](../../design-experiment/references/power.md).

## Small counts

Under 10 events in any cell the script warns: Wald and Katz intervals are unreliable there. Use Fisher's exact test and a score-based interval (Newcombe), and report the raw counts, as [reporting.md](../../../references/reporting.md) asks. With zero events in an arm the script stops.
