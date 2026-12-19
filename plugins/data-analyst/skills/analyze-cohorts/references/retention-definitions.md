# Retention definitions

The same events give different retention numbers under each definition below. Pick one, name it in every table, and keep it fixed across the cohorts being compared.

## Bounded, unbounded, bracketed

| Type | Retained at age k means | Behaviour | Use for |
|---|---|---|---|
| Bounded (classic, "N-day") | Active in period k | Rises and falls; lowest of the three | Habitual products, where a healthy user returns every period |
| Unbounded (rolling) | Active in period k or any later one | Falls or holds with age; grows the longer the cohort is watched | "Did they ever come back", churn as "gone for good" |
| Bracketed | Active in a window of periods (days 7 to 13) | Between the two | Daily data read at weekly resolution |

Unbounded retention for age k keeps rising for a cohort as more time passes, because a user who returns next year counts. Two cohorts are comparable only when watched to the same horizon, which is why `retention.py` requires `--horizon` in that mode and marks a cohort immature until the horizon has closed. It also means the most recent ages of an unbounded curve are the least settled.

1 − unbounded retention at age k is the share who were last seen before age k: the churn figure, under "churned = never seen again within the horizon".

## Calendar periods against relative periods

`retention.py` uses **calendar periods**: the cohort is the calendar month (or ISO week) of signup, and age 1 is the next calendar month.

- A user who signs up on the 30th has a one-day age 0 and reaches age 1 two days later. Age 1 therefore mixes users 1 to 59 days after signup.
- For a monthly cohort table this is the convention readers expect, and it lines up with the calendar events on the diagonals.

**Relative periods** measure from each user's own signup: age k covers days `7k` to `7k + 6` after signup. Every user gets the same exposure, at the price of periods that do not line up with the calendar. Prefer them for day-N retention and for anything where the first days matter. To use the script this way, compute `floor(days_since_signup / 7)` in the warehouse and build the matrix there, or pass a daily period and group the age columns.

"Day 7 retention" is ambiguous three ways: active exactly on day 7 (bounded, daily), active on any of days 1 to 7 (a bracket), or active on day 7 or later (unbounded). The first is the usual meaning in consumer products. Ask, and note that day 0 is the signup day, so day 7 is the eighth calendar day.

## Maturity

A cell (cohort c, age k) is complete when the whole of period c + k has ended and its data has landed. With relative periods the test is per user: the cohort's last user to sign up has reached the end of age k. A daily cohort with weekly relative ages matures a full week after a calendar reading suggests.

Late-arriving events make the newest complete cells read low for a few days. Set `--as-of` to the last date known to be fully loaded, which is often earlier than yesterday.

## Users, accounts, revenue

- **User (logo) retention**: the share of users or accounts still active or still paying.
- **Gross revenue retention**: revenue kept from the cohort's starting revenue, counting churn and downgrades, capped at 100%.
- **Net revenue retention**: the same plus expansion from the same customers. It can exceed 100% while most customers leave, when a few large ones expand.

Quote user and revenue retention side by side for a subscription business. A revenue-weighted figure is dominated by the largest accounts; give the count of accounts behind it.

For subscriptions, define the return event as "had an active paid subscription at period end", and decide how a pause, a failed payment in its grace period and an annual plan in mid-term are treated. An annual plan cannot churn for eleven months: split monthly and annual plans, or the blended curve shows a cliff at month 12 that is only a renewal date.

## Averages and curves

- Average retention at age k across cohorts is a pooled rate: total retained over total cohort size, restricted to cohorts complete at age k. The set of cohorts changes from column to column, so an averaged curve can rise with age when the older cohorts were stronger. Say which cohorts each point covers, or draw the curve from a fixed set.
- Expected lifetime as `1 / churn rate` holds only when the churn rate is constant with age. It rarely is: churn is highest early. Applied to an early-age rate it understates lifetime; applied to a late-age rate it overstates it.
- A resurrected user (inactive, then active again) is retained under the unbounded definition throughout and under the bounded one only in the periods they showed up. Rising bounded retention at later ages is resurrection, a reactivation campaign or a seasonal product.
