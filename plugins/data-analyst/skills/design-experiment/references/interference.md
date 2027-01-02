# Interference between units

Read this when one unit's treatment can change another unit's outcome. A standard A/B test assumes it cannot.

## Recognise it

| Setting | How treatment leaks into control |
|---|---|
| Two-sided marketplace | Treated buyers take supply that control buyers would have had |
| Shared budget or inventory | Ad pacing, promotions with a cap, limited stock |
| Social or collaborative product | A treated user's messages, invites or content reach control users |
| Ranking and recommendations | Treated items are reordered against control items in the same list |
| Shared capacity | Latency or queueing that depends on total load |

The naive estimate is biased. In the competitive cases it is biased upward: treatment gains partly by taking from control, so the difference between arms overstates what happens at full launch, and a test can show a clear win while the launch moves nothing. Where treatment spills a benefit onto control (a treated user's invites reach control users), it is biased toward zero.

Ask of every design: if every unit were treated, would each unit's outcome be what it was when half were?

## Designs

**Cluster randomization.** Randomize groups inside which most interaction happens (a city, an account, a store, a graph community) and treat every unit in the group alike.

- The sample size is driven by the number of clusters. Use the design effect or, better, the linearized standard deviation with clusters as the unit ([power.md](power.md)).
- Analyse at the cluster. Unit-level rows with a cluster id go through the clustered path of `analyze-ab-test`.
- Balance matters with few clusters: stratify or pair clusters on size and baseline before randomizing, and plan a permutation test.
- Interaction that crosses cluster boundaries (commuters, cross-city sellers) leaves some of the bias in place. Estimate what share of interactions the clusters contain, and state it.

**Switchback.** When one market cannot be split, alternate the whole market between treatment and control over time windows.

- The randomization unit is the (market, window) cell, and the cells are the sample.
- Choose a window longer than the carryover (how long a treated period keeps affecting the next) and drop a burn-in at the start of each window.
- Randomize the sequence. Strict alternation aligns arms with time of day or day of week.
- Cover whole weeks so each arm sees every hour of every weekday about equally.
- Adjacent windows are correlated. Use a variance estimate that allows for it, or a permutation test over the randomized sequence.

**Two-sided or budget-split designs.** For ads and marketplaces, split the shared resource (the budget, the inventory) between arms so each arm competes only with itself. This needs platform support; name it in the design when it exists.

## When none of these fit

Say so in the design. Report the unit-level estimate as an upper bound on the launch effect, state the direction of the bias, and plan a holdback at launch (a small share of units or clusters kept on control) to measure the real effect.
