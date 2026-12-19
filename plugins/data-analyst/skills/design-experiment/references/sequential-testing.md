# Looking before the end

Read this before a design allows anyone to act on the primary metric early, and when analysing a test that was stopped or extended.

## What peeking costs

A fixed-horizon test holds its false positive rate for one look at the planned sample. Testing at 1.96 on every look and stopping at the first crossing does not: with no true effect, 5 equally spaced looks reject 14% of the time and 14 daily looks 22% (simulated, two-sided 0.05). The interval reported at an early stop is too narrow and the estimate is biased away from zero.

Extending a test because the result is close is the same error in the other direction: the stopping time depends on the data.

## Options

| Plan | Use when | Cost |
|---|---|---|
| **Fixed horizon** | Nobody needs an answer early | None. One analysis at the planned n |
| **Group sequential**, O'Brien-Fleming bounds | A few scheduled looks, stop early only on a large effect | Maximum n up about 3% at 5 looks; the final test is close to 1.96 |
| **Group sequential**, Pocock bounds | A few scheduled looks, early stop is likely and valuable | Maximum n up about 23% at 5 looks; every look tests at the same, stricter bound |
| **Always-valid inference** (mixture sequential probability ratio test, confidence sequences) | Continuous monitoring with no fixed schedule | Intervals wider than fixed-horizon at every n; needs a mixing parameter chosen before launch |

Two-sided critical values at alpha 0.05 for K equally spaced looks (checked by simulation: type I error 0.050 for both at K = 5):

| K | O'Brien-Fleming, look k | Pocock, every look | Maximum n vs fixed, O'Brien-Fleming | Pocock |
|---|---|---|---|---|
| 5 | `2.040 * sqrt(5/k)`: 4.562, 3.226, 2.634, 2.281, 2.040 | 2.413 | 1.028 | 1.229 |

The inflation factors are for 80% power. Multiply the fixed-horizon n from `sample_size.py` by the factor to get the maximum sample; the expected sample when the effect is real is smaller.

For any other number or spacing of looks, use an alpha-spending function (Lan-DeMets) and compute the bounds with a library (R's `gsDesign` or `rpact`) instead of by hand:

- O'Brien-Fleming-like: `alpha(t) = 2 - 2*Phi(z(1 - alpha/2) / sqrt(t))`
- Pocock-like: `alpha(t) = alpha * ln(1 + (e - 1)*t)`

`t` is the fraction of the planned information (sample) seen so far. Spending functions let the looks move, as long as their timing does not depend on the observed effect.

## What the design records

- The method and, for group sequential, the number of looks, the information fraction of each and the boundary at each.
- The maximum sample, with its inflation over the fixed-horizon n.
- Whether there is a futility bound, and whether it is binding.
- That each look still falls on a whole week where the weekly cycle matters, or that the looks compare like with like.
- That the estimate and interval at an early stop will come from the sequential method. A naive interval at a stopped test overstates the effect.

## Looks that cost nothing

These do not touch the primary metric's error rate and need no correction:

- The sample ratio mismatch check and exposure integrity, daily from the first day. Because it repeats, hold it to p < 0.001.
- Data quality: events firing in every arm, no arm missing a platform.
- Stopping for harm. Abandoning a test early can lower its power and cannot raise the rate of false ships. Write the harm threshold on each guardrail into the design so the stop is a rule and not a reaction.

## At analysis

- A test stopped early with no sequential plan: report the nominal interval, say plainly that it does not hold its stated coverage, and treat the result as a hypothesis for a rerun.
- A test extended past its planned end with no plan: the planned-n analysis is the pre-registered result. Report the extended result beside it, labelled exploratory.
- A test with a plan: use the plan's boundary for the look reached, and the plan's adjusted estimate.
