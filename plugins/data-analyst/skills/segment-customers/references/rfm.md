# RFM

Recency, frequency and monetary value, each computed per customer over one window ending at the as-of date.

| Dimension | Definition to fix | Common slip |
|---|---|---|
| Recency | Days from the last qualifying purchase to the as-of date | Measuring to today, so scores change with the day the query runs |
| Frequency | Count of orders (distinct order ids) in the window | Counting order lines, or counting a refunded order |
| Monetary | Net spend in the window, or spend per order | Using total spend, which mostly repeats frequency |

Total spend and frequency are strongly correlated, so three scores can carry two dimensions of information. Using average order value for the third dimension keeps it independent of frequency. Say which was used.

## Scoring

Score each dimension from 1 to 5, with 5 best (most recent, most frequent, highest spend). Recency is reversed: fewer days scores higher.

**Quantiles break on ties.** In most transactional data over half of customers have exactly one order. Quintiles of frequency then put customers with the same value into different scores, by row order. Check the distribution first:

- When one value holds more than a fifth of customers, set the cut points by hand on business thresholds (1 order, 2, 3 to 4, 5 to 9, 10 or more).
- When a dimension has fewer than five distinct values in practice, score it on fewer levels.

**Quantiles drift.** A quintile boundary is relative to the population on the day it was computed, so a customer can change score without changing behaviour, and "top 20%" always holds 20% however the business is doing. For segments that will be tracked over time, compute cut points once, record them with their date, and reuse them. Revisit them on a schedule and say when they changed.

## From scores to segments

125 score combinations are too many to act on. Collapse them into the number of treatments from step 1, by rule, and write the rule down. A common starting map, to be adjusted to the decision:

| Segment (name by behaviour) | Rule on scores |
|---|---|
| Recent, frequent, high value | R 4 to 5, F 4 to 5, M 4 to 5 |
| Frequent, moderate value | R 3 to 5, F 3 to 5, M 1 to 3 |
| New, one or two orders | R 4 to 5, F 1 to 2 |
| Formerly frequent, now quiet | R 1 to 2, F 3 to 5 |
| One order, long ago | R 1 to 2, F 1 to 2 |
| Middle | Every remaining combination |

Check that the rules assign every customer to exactly one segment: count customers per segment, confirm the counts sum to the population, and list any score combination that falls through.

## Limits

- **New customers** have high recency and low frequency by construction. Tenure separates "new" from "infrequent"; keep new customers as their own segment or score frequency per month of tenure.
- **Seasonal buyers** (annual renewals, holiday shoppers) look lapsed for most of the year. Set the window to cover at least one full cycle.
- **Non-transactional products** (subscriptions, free products) have no purchase recency. Replace the dimensions with their usage analogues (days since last active, active days in the window, depth of use) and call the result by what it measures.
- RFM describes the past. A customer scored "formerly frequent, now quiet" may have churned already; whether a win-back offer works on that segment is an experiment.
