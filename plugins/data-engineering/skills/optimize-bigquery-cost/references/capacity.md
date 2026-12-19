# Capacity: On-Demand, Editions, Reservations, Commitments

For when the user asks whether to move to Editions, how to size a reservation, or whether to buy a commitment, and for a project already on Editions whose capacity bill is the largest driver.

Buying a commitment and changing an edition are the user's own steps in the console. The skill gives the analysis and the path, and no command for either. Creating or resizing a reservation (baseline, autoscaling maximum, assignments) is a `needs-approval` action: show the exact change, what it does to the bill and what it does to queueing at peak, and wait.

## The two ways compute is billed

- **On-demand**: per byte billed. No idle cost. A query that reads little and computes a lot is cheap. A minimum of 10 MiB is billed per query and per table referenced.
- **Editions** (Standard, Enterprise, Enterprise Plus): per slot-hour of capacity, in a **reservation** that projects are assigned to. A reservation has a **baseline**, billed around the clock whether used or not, and optional **autoscaling** up to a maximum, billed while it is scaled up. Bytes read do not matter. **Commitments** of one or three years lower the price of a fixed number of slots on Enterprise and Enterprise Plus. Standard has no commitments.

Rates, commitment discounts and the features each edition includes differ by region and change over time. Read them from the [pricing page](https://cloud.google.com/bigquery/pricing) and the edition comparison in the documentation, or from the user's contract. Quote none from memory. Check that the cheapest edition has the features the workload uses before recommending it.

## Should an on-demand project move to Editions

**1. A first screen from job history.** From query 1 in [where-the-money-goes.md](where-the-money-goes.md), over a full normal month:

```
implied price per slot-hour = on-demand spend ÷ slot-hours the jobs used
```

Compare it with the pay-as-you-go slot-hour rate of the edition in question.

- Implied price well above the edition's rate: the workload reads a lot of data per unit of compute. Capacity pricing is worth a real evaluation.
- Implied price near or below it: the workload computes a lot on little data. On-demand is likely cheaper, and the lever is elsewhere.

This is a screen, and it flatters Editions. Slot-hours used is a floor on slot-hours billed: the autoscaler adds capacity in steps (50 slots, per the Google source material) and bills each step for at least a minute, so short bursts pay for more than they use, and any baseline is paid while idle. Say all of that next to the number.

**2. The shape of demand.** The hourly profile query (query 10, second part) shows whether demand is steady or spiky. Steady demand around the clock suits a baseline, and later a commitment. Demand that is near zero most hours with sharp peaks suits a low or zero baseline with autoscaling and a maximum the user is comfortable paying for. A maximum set too low makes queries queue and run slower: it trades money for time, and the user chooses that trade.

**3. The Slot Estimator.** It replays up to 30 days of the project's own history against capacity options and recommends the lowest-cost combination of baseline, autoscaling and commitment that covers the 99th percentile of demand, which a formula on job totals cannot do. Send the user there for the number to act on, with the project and location filled in:

```
https://console.cloud.google.com/bigquery/admin/reservations;region=<location>/slot-estimator;source=EDITION_UNSPECIFIED;resourceType=PROJECT;resource=<project>?project=<project>
```

In the console URL the location is bare (`us`, `europe-west1`), without the `region-` prefix. If the link does not resolve, the path is BigQuery, Capacity management, Slot estimator, with On-demand as the source. It compares pay-as-you-go with one-year and three-year commitments.

**4. Split by workload when the answer is mixed.** Assignment to a reservation is by project (or folder, or organization). A scan-heavy pipeline and a compute-heavy one in the same project cannot be billed differently. Moving one of them to its own project lets each sit on the model that suits it. Query 2, with bytes billed and slot-hours side by side per hash, shows which workloads lean which way.

Done when the user has: the implied price with its caveats, the demand shape, the Slot Estimator link, and a statement of what would have to be true for Editions to cost less.

## Already on Editions

From query 10, per reservation and per day: baseline slot-hours, autoscale slot-hours and the slot-hours the jobs used.

- **Baseline mostly idle.** Used slot-hours far below baseline slot-hours, day after day. The lever is a lower baseline with autoscaling above it. The saving is the idle baseline slot-hours times the rate, less the autoscale hours that replace part of them.
- **Baseline not covered by a commitment.** Commitments are bought for the edition and pooled across its reservations. Baseline slots beyond the committed total are billed at the pay-as-you-go rate around the clock. Compare the sum of baselines with `INFORMATION_SCHEMA.CAPACITY_COMMITMENTS`. This often appears after a commitment expires and the baseline stays. Either lower the baseline or cover the steady part with a commitment.
- **Commitment larger than steady demand.** The user pays for slots that nothing uses, for the rest of the term. Bring it up ahead of the renewal date, and have the user check their terms for what can change before then.
- **Autoscaling driven by bursts.** High autoscale slot-hours from many short peaks, typically schedules that all start on the hour and dashboards that refresh together. Levers: stagger the schedules, give interactive and batch work separate reservations with their own maximums, and reduce the work itself with [query-rewrites.md](query-rewrites.md).
- **Charges under "BigQuery Reservation API" with no reservation.** Notebook runtimes, Spark procedures, data transfer runs and managed table maintenance bill as slot-hours. Billing reports grouped by the label `goog-bq-feature-type` name the feature.

The Slot Estimator has a view for an existing edition:

```
https://console.cloud.google.com/bigquery/admin/reservations;region=<location>/slot-estimator;source=<ENTERPRISE or ENTERPRISE_PLUS>?project=<admin project>
```

It gives no recommendations for Standard.

A commitment is a purchase for a fixed term. State the term, that it is billed whether used or not, and that the steady floor it should match is the demand that remains after the query and table levers, not before. Sizing a commitment to today's wasteful workload locks the waste in. The purchase is the user's, in the console.

## BI Engine and search indexes

Propose these only when the ranked list shows the workload they fit. Each adds a cost of its own.

**BI Engine** is an in-memory layer for dashboard queries from BI tools. It is paid for as a reservation of memory, set up by the user in the console (BigQuery, Administration, BI Engine). It fits when a top driver is many small dashboard queries against a few tables. It does not accelerate queries on wildcard or external tables, tables with row-level security, or queries using JavaScript functions, and it handles joins only from a large table to a few small ones. Those queries fall back to normal execution and normal billing. After it is on, `bi_engine_statistics.bi_engine_mode` in job history shows `FULL`, `PARTIAL` or `DISABLED` per query, with reasons. Where dashboards repeat a join or an aggregation, a materialized view in front does more than memory alone.

**A search index** fits when a top driver is repeated lookups of specific values (an ID, an IP address, an error code) in string or JSON columns of a table of at least 10 GB, and the queries use `SEARCH` or can be rewritten to. An index on a smaller table is not populated. `SEARCH` matches tokens, so its results can differ from `LIKE '%term%'` or `REGEXP_CONTAINS`: show the difference before proposing the rewrite. The index is stored and billed as storage. Creating one is a `needs-approval` action:

```sql
CREATE SEARCH INDEX <index name> ON `<project>.<dataset>.<table>`(<column>, <column>);
```

Check `INFORMATION_SCHEMA.SEARCH_INDEXES` in the dataset for `index_status = 'ACTIVE'` and `coverage_percentage` above zero before relying on it, and `search_statistics.index_usage_mode` in job history after queries run.
