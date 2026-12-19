# Decomposing a change

How the parts of a change are computed, and how to read them. `scripts/decompose.py` does the first two methods.

## Pick the method by the metric's form

| Metric | Form | Method |
|---|---|---|
| Conversion, churn rate, average order value, click-through | `sum(numerator) / sum(denominator)` | Mix and rate |
| Revenue, orders, signups | `sum(value)`, with value = units × value per unit | Volume and value |
| Revenue = sessions × conversion × order value | Product of factors | Log change per factor |
| Completion of a multi-step flow | Chain of step rates | Count the unit at each step, find the step whose rate moved, then mix and rate on that step |

A ratio is decomposed as a ratio of sums. An average of per-segment rates is a different number and does not decompose this way.

## Mix and rate

Total rate `R = Σ w_i × r_i`, where `w_i` is the segment's share of the denominator and `r_i` its rate.

- Rate effect of segment i: `(r_after − r_before) × (w_before + w_after) / 2`
- Mix effect of segment i: `(w_after − w_before) × ((r_before + r_after) / 2 − R_mid)`, with `R_mid = (R_before + R_after) / 2`

The two sum to the change in `R` exactly. The midpoint weights split the **interaction term** (change in weight × change in rate) equally between the effects, so nothing is left over and swapping which period is the base only flips the signs. A base-period version (hold weights at the earlier period) leaves an interaction term that has to be reported as a third line; quote the midpoint version unless the team's standard says otherwise.

Subtracting `R_mid` changes no total, because the weight changes sum to zero. It makes each segment's mix effect readable: a segment with a below-average rate that grows its share gets a negative mix effect.

A segment present in one period only has no rate change. Its one observed rate stands for both periods, so its whole contribution is mix.

## Volume and value

Total `T = Σ n_i × v_i`, units times value per unit.

- Volume effect: `(n_after − n_before) × (v_before + v_after) / 2`
- Value effect: `(v_after − v_before) × (n_before + n_after) / 2`

A volume move points at acquisition, traffic or availability. A value move points at price, discounting, basket size or currency.

## Product of factors

When `M = A × B × C`, the log changes add: `ln(M_after / M_before) = ln(A_after / A_before) + ln(B…) + ln(C…)`. Each factor's share of the change is its log change divided by the total log change.

Example: sessions 100,000 to 110,000, conversion 2.0% to 1.7%, order value 50 to 52. Revenue 100,000 to 97,240. Log changes: +0.0953, −0.1625, +0.0392, total −0.0280. Conversion's share is 580% of the fall, offset by sessions and order value. Report it as "conversion cost 15%, offset by 10% more sessions and 4% higher order value", and decompose conversion by segment next.

Percentage changes of the factors do not add (10% − 15% + 4% is not −2.76%). Use the logs for shares and quote the plain percentages beside them.

## Simpson's paradox

Every segment's rate moves one way and the total moves the other, because weight shifted toward the segments with lower (or higher) rates. The script flags it. The same shift, in a milder form, is behind most "conversion fell" questions where no segment's rate changed much.

What to say: the segment rates, the weights before and after, and that the total moved on mix. What to avoid saying: that conversion, retention or any per-user behaviour got worse.

## Reading shares

- A share over 100% means other segments moved the other way. Say so, and give the offsetting segments.
- When the total change is near zero, shares blow up. Report the effects in the metric's own units.
- The largest segment usually has the largest absolute effect. Compare its share of the change to its weight before calling it the driver.
- Effects are computed for one dimension at a time. Effects from two dimensions (channel and device) overlap and are not added together.

## Drilling inside a segment

To split a driver segment by a second dimension, filter the extract to that segment and run the script again with the second dimension as `--segment`. The effects then sum to that segment's own change (its rate change in rate mode, its value change in total mode), which is a different total from the top-level effect once mix is involved. State which total each table sums to.
